"""Training the three classifiers on one feature set (manuscript Section 4.5).

For one dataset, feature arm, selection condition, frame combination and version:
1. MediaPipe arm only: missing values are filled with the training mean (dataset.py).
2. The frames are combined (combine.py); change and similarities use frames
   standardized with training statistics.
3. The combined vectors are standardized with the training split's mean and standard
   deviation.
4. SMOTE (5 neighbors, seed 41 + i) balances the standardized training vectors. All
   three classifiers are trained on the same balanced data. No class weights.
5. MLP (AdamW, lr 1e-3, weight decay 1e-4, batch 64, unweighted cross-entropy, at most
   20 epochs, learning rate halved after more than 3 epochs without improvement of the
   validation loss, stop after 10, best validation loss kept), SVM (RBF, C = 1,
   gamma "scale"), Random Forest (100 trees, no depth limit).

The training functions never receive test labels: only test vectors.
"""

import copy
import random

import numpy as np
import torch
from imblearn.over_sampling import SMOTE
from joblib import parallel_config
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from torch import nn

from combine import FrameScaler, combine
from dataset import fill_missing
from model import EngagementMLP

CLASSIFIERS = ("mlp", "svm", "rf")
SMOTE_NEIGHBORS = 5
MLP_LR = 1e-3
MLP_WEIGHT_DECAY = 1e-4
MLP_BATCH = 64
MLP_MAX_EPOCHS = 20
MLP_LR_PATIENCE = 3
MLP_STOP_PATIENCE = 10
RF_TREES = 100


def set_seed(seed):
    """Seeds Python, NumPy and torch, and returns a torch generator for batch order."""
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    generator = torch.Generator()
    generator.manual_seed(seed)
    return generator


def use_deterministic_torch(threads):
    """CPU only, deterministic kernels, a fixed number of threads: a run gives the same
    numbers whether or not the pipeline was stopped and continued in between."""
    torch.use_deterministic_algorithms(True)
    torch.set_num_threads(int(threads))


def smote(x, y, seed):
    """Balances the classes with SMOTE. With fewer than two examples of the smaller
    class (synthetic tests only), the data are returned unchanged."""
    counts = np.bincount(y, minlength=2)
    smaller = counts.min()
    if smaller < 2 or counts[0] == counts[1]:
        return x, y, {"smote_neighbors": None, "n_synthetic": 0}
    neighbors = min(SMOTE_NEIGHBORS, smaller - 1)
    x_res, y_res = SMOTE(k_neighbors=neighbors, random_state=seed).fit_resample(x, y)
    return x_res, y_res, {"smote_neighbors": int(neighbors), "n_synthetic": int(len(y_res) - len(y))}


def prepare(train, val, test, combination, seed):
    """Steps 1-4 for one feature set. Returns the balanced training data and the
    standardized validation and test vectors."""
    train, val, test = fill_missing(train, val, test)
    scaler = FrameScaler().fit(train.frames, train.lengths)
    vectors = [combine(fs.frames, fs.lengths, combination, scaler) for fs in (train, val, test)]
    standardizer = StandardScaler().fit(vectors[0])
    x_train, x_val, x_test = (standardizer.transform(v).astype(np.float32) for v in vectors)
    x_res, y_res, info = smote(x_train, train.y, seed)
    info.update({"n_train": int(len(train.y)), "n_train_balanced": int(len(y_res)),
                 "dim": int(x_train.shape[1])})
    return {"x_train": x_res.astype(np.float32), "y_train": y_res.astype(np.int64),
            "x_val": x_val, "y_val": val.y, "x_test": x_test, "info": info}


def _loss(model, x, y, loss_fn):
    model.eval()
    with torch.no_grad():
        return float(loss_fn(model(torch.from_numpy(x)), torch.from_numpy(y)))


def train_mlp(data, seed, report=None, max_epochs=MLP_MAX_EPOCHS):
    generator = set_seed(seed)
    x, y = torch.from_numpy(data["x_train"]), torch.from_numpy(data["y_train"])
    model = EngagementMLP(x.shape[1])
    optimizer = torch.optim.AdamW(model.parameters(), lr=MLP_LR, weight_decay=MLP_WEIGHT_DECAY)
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer, mode="min", factor=0.5,
                                                           patience=MLP_LR_PATIENCE)
    loss_fn = nn.CrossEntropyLoss()
    best, best_state, best_epoch, stale, epochs = float("inf"), None, 0, 0, 0
    for epoch in range(1, max_epochs + 1):
        model.train()
        order = torch.randperm(len(y), generator=generator)
        for start in range(0, len(y), MLP_BATCH):
            batch = order[start:start + MLP_BATCH]
            loss = loss_fn(model(x[batch]), y[batch])
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
        val_loss = _loss(model, data["x_val"], data["y_val"], loss_fn)
        scheduler.step(val_loss)
        epochs = epoch
        if val_loss < best:
            best, best_state, best_epoch, stale = val_loss, copy.deepcopy(model.state_dict()), epoch, 0
        else:
            stale += 1
        if report is not None:
            report(epoch, max_epochs, "MLP epochs")
        if stale >= MLP_STOP_PATIENCE:
            break
    model.load_state_dict(best_state)
    model.eval()

    def predict(x_eval):
        with torch.no_grad():
            p = torch.softmax(model(torch.from_numpy(x_eval)), dim=1)[:, 1].numpy()
        return (p >= 0.5).astype(np.int64), p.astype(np.float64)

    return predict, {"epochs_run": epochs, "best_epoch": best_epoch, "best_val_loss": best}


def train_sklearn(kind, data, seed, threads=1):
    if kind == "svm":
        model = SVC(kernel="rbf", C=1.0, gamma="scale")
        model.fit(data["x_train"], data["y_train"])

        def predict(x_eval):
            return model.predict(x_eval).astype(np.int64), model.decision_function(x_eval)
    elif kind == "rf":
        # Threads, not processes: inside a pipeline worker joblib refuses to start processes
        # and would fall back to one thread. The trees are the same for any thread count.
        model = RandomForestClassifier(n_estimators=RF_TREES, random_state=seed, n_jobs=threads)
        with parallel_config(backend="threading", n_jobs=threads):
            model.fit(data["x_train"], data["y_train"])

        def predict(x_eval):
            with parallel_config(backend="threading", n_jobs=threads):
                return model.predict(x_eval).astype(np.int64), model.predict_proba(x_eval)[:, 1]
    else:
        raise ValueError(kind)
    return predict, {}


def train_and_predict(kind, data, seed, report=None, threads=1):
    """Trains one classifier and predicts the validation and test clips."""
    if kind == "mlp":
        predict, info = train_mlp(data, seed, report)
    else:
        predict, info = train_sklearn(kind, data, seed, threads)
    val_pred, val_score = predict(data["x_val"])
    test_pred, test_score = predict(data["x_test"])
    return {"val_pred": val_pred, "val_score": val_score, "test_pred": test_pred,
            "test_score": test_score, "info": info}
