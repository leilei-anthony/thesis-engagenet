"""The learned selector (manuscript Section 4.4, "Learned"): attention-based
multiple-instance learning (Ilse et al., 2018) with gated attention.

A clip is a bag of its valid frames. Each frame is described by its first-pass
signals: the 956 centered landmark coordinates of Equation 4.1 and the 32 pose values,
standardized with training-split statistics (a missing pose becomes the training mean,
i.e. 0 after standardization). A small network turns each frame into 64 values,
weights the frames by gated attention (weights of a clip sum to 1), and classifies the
clip from the weighted average. The trained weights are the selection scores.

Cross-fitting: within each dataset and version, the training participants are divided
into five groups; the selector of group j is trained on the other four and chooses the
frames of group j. Validation and test clips get the average weights of the five.
Early stopping uses a held-out part of the selector's own training participants, never
the validation split. 5 versions x 5 groups = 25 selectors per dataset.
"""

import copy

import numpy as np
import torch
from torch import nn

from selection import centered_landmarks

N_FOLDS = 5
HOLDOUT_SHARE = 0.2
HIDDEN = 64
ATTENTION = 64
LEARNING_RATE = 1e-3
WEIGHT_DECAY = 1e-4
BATCH_SIZE = 64
MAX_EPOCHS = 20
LR_PATIENCE = 3
STOP_PATIENCE = 10
LANDMARK_INPUTS = 956
POSE_INPUTS = 32
INPUT_DIM = LANDMARK_INPUTS + POSE_INPUTS


def frame_inputs(pass1):
    """The selector's raw input for every valid frame of a clip: [n_valid, 988], with
    NaN where no pose was found."""
    valid = pass1["valid"]
    n = int(valid.sum())
    if n == 0:
        return np.zeros((0, INPUT_DIM), dtype=np.float32)
    landmarks = centered_landmarks(pass1["landmarks"]).reshape(n, LANDMARK_INPUTS)
    pose = pass1["pose"][valid]
    return np.concatenate([landmarks, pose], axis=1).astype(np.float32)


class RunningMoments:
    """Mean and standard deviation per column, ignoring NaN, accumulated clip by clip."""

    def __init__(self, dim):
        self.count = np.zeros(dim)
        self.total = np.zeros(dim)
        self.squares = np.zeros(dim)

    def add(self, x):
        x = np.asarray(x, dtype=np.float64)
        present = ~np.isnan(x)
        self.count += present.sum(axis=0)
        self.total += np.where(present, x, 0).sum(axis=0)
        self.squares += np.where(present, x * x, 0).sum(axis=0)

    def result(self):
        count = np.maximum(self.count, 1)
        mean = self.total / count
        var = np.maximum(self.squares / count - mean ** 2, 0)
        std = np.sqrt(var)
        std[std < 1e-8] = 1.0
        return mean, std


def standardize(x, mean, std):
    z = (np.asarray(x, dtype=np.float64) - mean) / std
    return np.nan_to_num(z, nan=0.0).astype(np.float32)


def participant_folds(participant_counts, seed, n_folds=N_FOLDS):
    """Assigns participants to ``n_folds`` groups with similar numbers of clips: shuffled
    with the version's seed, then each goes to the group with the fewest clips so far.
    participant_counts: {participant: number of clips}. Returns {participant: group}."""
    participants = sorted(participant_counts)
    order = np.random.default_rng(seed).permutation(len(participants))
    load = np.zeros(n_folds)
    folds = {}
    for i in order:
        p = participants[i]
        group = int(np.argmin(load))
        folds[p] = group
        load[group] += participant_counts[p]
    return folds


def holdout_participants(participants, seed, fold, share=HOLDOUT_SHARE):
    participants = sorted(participants)
    n = max(1, int(round(share * len(participants))))
    rng = np.random.default_rng([seed, fold])
    return set(np.array(participants)[rng.permutation(len(participants))[:n]].tolist())


class GatedAttentionMIL(nn.Module):
    def __init__(self, input_dim=INPUT_DIM, hidden=HIDDEN, attention=ATTENTION):
        super().__init__()
        self.embed = nn.Sequential(nn.Linear(input_dim, hidden), nn.ReLU())
        self.attention_v = nn.Linear(hidden, attention)
        self.attention_u = nn.Linear(hidden, attention)
        self.attention_w = nn.Linear(attention, 1)
        self.classifier = nn.Linear(hidden, 2)

    def forward(self, x, mask):
        """x: [B, T, D]; mask: [B, T], True for real frames. Returns logits [B, 2] and
        attention weights [B, T] (0 on padding, summing to 1 over each clip)."""
        h = self.embed(x)
        a = self.attention_w(torch.tanh(self.attention_v(h)) * torch.sigmoid(self.attention_u(h)))
        a = a.squeeze(-1).masked_fill(~mask, float("-inf"))
        weights = torch.softmax(a, dim=1)
        z = torch.bmm(weights.unsqueeze(1), h).squeeze(1)
        return self.classifier(z), weights


class Bags:
    """Clips as bags of frames, read from one standardized matrix: rows
    offsets[i]:offsets[i+1] are the frames of clip i."""

    def __init__(self, matrix, offsets, clip_ids):
        self.matrix = matrix
        self.offsets = np.asarray(offsets)
        self.clip_ids = list(clip_ids)
        self.position = {c: i for i, c in enumerate(self.clip_ids)}

    def __len__(self):
        return len(self.clip_ids)

    def length(self, i):
        return int(self.offsets[i + 1] - self.offsets[i])

    def batch(self, indices):
        lengths = [self.length(i) for i in indices]
        t = max(lengths)
        x = np.zeros((len(indices), t, self.matrix.shape[1]), dtype=np.float32)
        mask = np.zeros((len(indices), t), dtype=bool)
        for row, (i, n) in enumerate(zip(indices, lengths)):
            x[row, :n] = self.matrix[self.offsets[i]:self.offsets[i + 1]]
            mask[row, :n] = True
        return torch.from_numpy(x), torch.from_numpy(mask)


def _epoch_loss(model, bags, indices, y, loss_fn):
    model.eval()
    total, count = 0.0, 0
    with torch.no_grad():
        for start in range(0, len(indices), BATCH_SIZE):
            chunk = indices[start:start + BATCH_SIZE]
            x, mask = bags.batch(chunk)
            logits, _ = model(x, mask)
            target = torch.as_tensor(y[chunk], dtype=torch.long)
            total += float(loss_fn(logits, target)) * len(chunk)
            count += len(chunk)
    return total / max(count, 1)


def train_selector(bags, y, train_idx, holdout_idx, seed, report=None, max_epochs=MAX_EPOCHS):
    """Trains one selector with the MLP's optimizer settings and maximum epochs, early
    stopping on the held-out participants. Returns the best model and its history."""
    torch.manual_seed(seed)
    generator = torch.Generator().manual_seed(seed)
    model = GatedAttentionMIL()
    optimizer = torch.optim.AdamW(model.parameters(), lr=LEARNING_RATE, weight_decay=WEIGHT_DECAY)
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer, mode="min", factor=0.5,
                                                           patience=LR_PATIENCE)
    loss_fn = nn.CrossEntropyLoss()
    y = np.asarray(y)
    train_idx = np.asarray(train_idx)
    holdout_idx = np.asarray(holdout_idx)
    best_loss, best_state, best_epoch, stale = float("inf"), None, 0, 0
    history = []
    for epoch in range(1, max_epochs + 1):
        model.train()
        order = train_idx[torch.randperm(len(train_idx), generator=generator).numpy()]
        for start in range(0, len(order), BATCH_SIZE):
            chunk = order[start:start + BATCH_SIZE]
            x, mask = bags.batch(chunk)
            logits, _ = model(x, mask)
            loss = loss_fn(logits, torch.as_tensor(y[chunk], dtype=torch.long))
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
        holdout_loss = _epoch_loss(model, bags, holdout_idx, y, loss_fn)
        scheduler.step(holdout_loss)
        history.append(holdout_loss)
        if holdout_loss < best_loss:
            best_loss, best_state, best_epoch, stale = holdout_loss, copy.deepcopy(model.state_dict()), epoch, 0
        else:
            stale += 1
        if report is not None:
            report(epoch, max_epochs, "selector epochs")
        if stale >= STOP_PATIENCE:
            break
    model.load_state_dict(best_state)
    return model, {"best_epoch": best_epoch, "best_loss": best_loss, "epochs_run": len(history),
                   "holdout_losses": history}


def attention_weights(model, bags, indices):
    """Attention weights of each clip's valid frames, as a list of arrays."""
    model.eval()
    out = []
    with torch.no_grad():
        for start in range(0, len(indices), BATCH_SIZE):
            chunk = list(indices[start:start + BATCH_SIZE])
            x, mask = bags.batch(chunk)
            _, weights = model(x, mask)
            for row, i in enumerate(chunk):
                out.append(weights[row, : bags.length(i)].numpy().astype(np.float64))
    return out
