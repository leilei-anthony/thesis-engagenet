# Implementation spec: main study

This is the spec for the code that runs the proposed study (manuscript Chapter 4, as of 8 December 2026). It replaces the 23 November spec, which described the earlier design: 10 conditions, an LSTM, background removal and zero-filling.

When this spec and the manuscript disagree, **the manuscript wins**. Section 7 lists the details Chapter 4 leaves open, how the code settles each one, and the manuscript wording I suggest changing.

The preliminary study's code is kept at the tag `prelim-icce2026`; the old scripts are removed from `main` (D36).

**Status:** written and tested on synthetic data only. No clip has been processed. The ethics gate forbids processing any clip, including a smoke test, before approval.

---

## 1. The design in one table

| | |
|---|---|
| Datasets | EngageNet and DAiSEE, each with its official split |
| Task | Highly-Engaged (level 3) against levels 0–2. EngageNet SNP clips are removed |
| Selection conditions (16) | `sme3`; `pos3/5/7`; `rand3/5/7`; `cp3/5/7` (k-Changepoint); `bocpd3/5/7`; `learned3/5/7` |
| Feature arms (2) | `mediapipe`: 52 blendshapes, 1,434 landmark values, 32 pose values and 2 fill indicators (1,520). `learned`: EmotiEffNet-B0 on a tight face crop (1,280) |
| Combinations (4) | `mean`, `concat`, `mean_change`, `mean_selfsim` |
| Classifiers (3) | `mlp`, `svm`, `rf` |
| Versions (5) | Version *i* uses seed 41 + *i* (42–46) for MLP weights and batch order, RF trees, SMOTE, random draw *i*, and the selectors of version *i* |
| Training runs | 16 × 4 × 3 × 5 × 2 arms × 2 datasets = **3,840** |
| Learned selectors | 5 versions × 5 participant groups = 25 per dataset |
| Comparisons | Per dataset and arm, families 1–8 hold 18, 18, 9, 9, 45, 3, 144 and 27 (273). Family 9 holds 48 per dataset. In all: **1,188** |

`python scripts/run_pipeline.py --dry_run` prints these counts from the code.

---

## 2. One command, safe to stop and continue

```
python scripts/run_pipeline.py --config configs/study.yaml
```

This runs every stage, for both datasets, in order:

```
pass1 → selectors → select → pass2 → assemble → train → analyze
```

The run can be stopped at any time:
- Ctrl+C once lets the running units finish, then stops.
- Ctrl+C twice stops at once.
- Closing the terminal, shutting down or a power cut are also safe.

Running the **same command** again continues: only units that were running are redone, and the results are identical to an uninterrupted run. The end-to-end test checks this by killing the pipeline hard at random moments.

| Piece | File | What it does |
|---|---|---|
| Ledger | `src/checkpoint.py` (`Ledger`) | SQLite (WAL, `synchronous=FULL`) at `<run_dir>/state.sqlite`. One row per unit: pending, running, done or failed. Only the main process writes to it |
| Atomic writes | `src/checkpoint.py` (`atomic_*`, `AtomicNpy`) | Each output is written to a temporary file, flushed with fsync, and renamed into place. A unit is marked done only after its files are in place |
| Restart | `scripts/run_pipeline.py` | On start, it deletes leftover temporary files and sets "running" units back to pending, giving back the attempt they had started, since the stop wasn't their fault. It also sets "done" units whose output files are missing back to pending |
| Workers | `src/runner.py` | Persistent `spawn` processes, one pipe each, a per-clip timeout, and dead or stuck workers replaced. BLAS and torch threads are fixed per worker (`threads_per_worker`) |
| Stop | `src/runner.py` (`StopFlag`) | The first SIGINT or SIGTERM stops new units from starting; the second stops at once |
| Determinism | everywhere | Every seed comes from the unit's identity (`version_seed(v)`, `(seed, crc32(clip_id))`, `(seed, fold)`), never from the order of work or the time. Torch runs on CPU with `use_deterministic_algorithms(True)` and a fixed thread count |
| Lock | `src/checkpoint.py` (`check_or_record_manifest`) | The first start records:<ul><li>the commit and the trees of `src/`, `scripts/`, `configs/` and `environment.yml`;</li><li>the config hash, leaving out `run_dir`, `workers` and `train_workers`, which change where the run lives and how many processes it uses but never its results (`threads_per_worker` stays in, since the BLAS thread count can change the last digits of a sum);</li><li>library versions, read from the installed package metadata without importing anything: numpy, scipy, pandas, scikit-learn, imbalanced-learn, torch, torchvision, threadpoolctl, each installed OpenCV package, mediapipe and emotiefflib;</li><li>a data fingerprint: label-file hashes, each clip's id, level, participant and video size, and the MediaPipe model hashes.</li></ul>A resume that finds any difference refuses and lists it. Uncommitted edits in those paths are refused (`--allow_dirty` is for synthetic tests only). Manuscript edits don't block a resume |
| Progress | `src/runner.py` (`Progress`) | An overall bar (`Stage 4/7 pass2`), a bar for the current stage (done/total, rate, time left, failures), and temporary inner bars for selector and MLP epochs. After a resume, each bar starts from the units already done. Progress is also appended to `<run_dir>/progress.log` |
| Status | `--status` | Done/total, failures with their last message, and the estimated time left, per stage, without running anything |
| Failures | `src/runner.py` | A failed unit (error, timeout, hash mismatch) is retried once at the end of its stage, then left as failed and reported. Its clip leaves the common set with that reason. A stage is marked complete once every unit is done or has failed twice. A complete stage is never revisited, so later stages always build on fixed inputs |
| Partial runs | `--until <stage>`, `--only <stage>` | Stop after a stage, or run one stage whose inputs are complete. `scripts/extraction/run_extraction.py`, `scripts/experiments/run_study.py` and `scripts/analysis/analyze_study.py` are thin wrappers for these |
| Exit codes | `scripts/run_pipeline.py` | 0: done, or stopped after `--until`. 1: a stage can't go on (for example, too many selectors failed); the message says why, and the finished work is kept. 2: the run can't continue (changed inputs, or a missing earlier stage). 3: stopped by the user |

**Run folder** (`run_dir` in the config; local only, never committed):

```
state.sqlite, progress.log, design.json, clips/<dataset>_<split>.csv
pass1/<dataset>/<split>/<clip>.npz
selectors/<dataset>/{norm.npz, mil_<split>.npy, mil_<split>_clips.npz}
selectors/<dataset>/v<i>/{fold<j>.pt, fold<j>_scores.npz, scores.npz}
selections/<dataset>/<split>/<clip>.json
pass2/<dataset>/<split>/<clip>.npz
features/<dataset>/<split>/{mediapipe.npy, learned.npy, frame_index.csv, selections.json,
                            clips.csv, common_clips.txt, exclusions.csv, outcomes.csv}
study/predictions/<dataset>/<arm>/<condition>/<classifier>__<combination>/v<i>.csv
study/runs.jsonl
analysis/<dataset>/*.csv, analysis/generalization/*.csv
```

---

## 3. Modules

Files are flat modules in `src/`, imported with `src` on the path (`pytest.ini` sets it).

### 3.1 `src/selection.py`: the five rules (§4.4)

Inputs are the valid frames of one clip:
- `scan_pos`: their positions among the scanned frames, sorted;
- their 2-D landmarks, `[n, 478, 2]`.

Rules return positions into V, sorted and distinct.

- **Runs.** Consecutive `scan_pos` form a run. A gap of invalid frames ends a run and counts toward every separation, because separations are in scanned frames.
- **n ≤ k:** every rule keeps all n frames. The check comes first.
- **SME:** `[0, n // 2, n − 1]`.
- **Positional:** `[((2j − 1) n) // (2k) for j = 1..k]`, integers only.
- **Random (nested):**
  - The draw orders the valid frames with `default_rng([41 + i, crc32(clip_id)])`.
  - Frames are kept in that order, skipping any frame fewer than 7 scanned frames from one already kept.
  - The skipped frames follow, in the same order.
  - The first k of this order are the draw at budget k, so the k = 3 picks lie inside the k = 5 picks, which lie inside the k = 7 picks.
- **k-Changepoint:**
  - Eq. 4.1 velocity within each run, smoothed within the run by `convolve(v, ones(5)/5, "full")[2:2+len(v)]` plus an edge pad (review fix C14). The velocity between f_t and f_t+1 belongs to f_t.
  - Candidates are each run's `find_peaks` maxima, so a run's first and last frames are never peaks.
  - They are then thinned to at least 7 scanned frames apart, using a port of scipy's `_select_by_peak_distance` on scanned positions.
  - The k highest are kept (`argsort(...)[-k:]`, as in the preliminary study).
  - On a single-run clip this equals the preliminary study's `find_peaks(distance=7)` exactly (tested).
- **k-BOCPD:**
  - **Signal:** a per-clip PCA of the centered landmarks (956 values), first 3 components (SVD), all divided by SD(PC1) (`ddof = 0`). A clip whose landmarks don't vary gets no scores.
  - **Model:** independent Gaussian components with a normal–inverse-gamma prior (0, 1, 2, 1). The predictive is a Student-t with 2α degrees of freedom and squared scale β(κ+1)/(ακ).
  - **Hazard and cap:** hazard 1/20. Run lengths beyond 50 are dropped and the rest renormalized.
  - **Score:** s→_t = P(r_{t+6} = 7), from the forward pass. The backward score is the reversed-order score of the same boundary (shifted by one). The two are averaged.
  - **Scoring range:** only frames with 0-based t ∈ [7, r − 7] within a run are scored; the rest get 0. So a run needs at least 14 frames.
  - **Selection:** as for velocity peaks.
  - **Check:** on 1-D signals this matches the defended illustration code to 1e-12 (`proposal-defense/figures/src/charts.py`).
- **Learned:** `select_from_scores(weights, scan_pos, k)` takes per-frame attention weights and selects from them as for the content-based rules.
- **`select_clip`** returns every condition's selection for one clip. The random and learned conditions are `{version: positions}`.

**Tests** (`tests/test_selection.py`):
- the spec anchors: `sme(20) = [0, 10, 19]`, `pos(20, 3/5/7)` and `pos(150, 3/5/7)`;
- n ≤ k and n = 0;
- random: reproducible, nested, separated, different across seeds and clips, with the fallback;
- smoothing parity with the old function (n = 6, 8, 40, 150) and the right length for n ≤ 5;
- single-run parity with the preliminary `find_peaks`;
- the peak example (`[8, 20]` and `[8, 20, 30]`);
- no velocity across gaps, and separations counted across gaps.

The BOCPD tests:
- 13 frames give no candidate, 14 give one, at 1-based frame L + 1;
- a lasting shift at frame 50 is found (score > 0.6; noise < 0.3);
- a lasting shift outscores a 3-frame excursion;
- the start bias is removed (max/min share per fifth < 1.45 on 300 noise clips; forward-only BOCPD puts more than 1.25 times its share in the first fifth);
- at least 12 candidates per 150-frame clip, with nesting;
- two posture shifts are found through the PCA;
- the sign of the components doesn't matter;
- a static face gives no candidates;
- parity with the illustration code.

### 3.2 `src/selector_mil.py`: the learned selector (§4.4, "Learned")

- **Input per valid frame:** 956 centered landmark values plus 32 pose values = 988 (`frame_inputs`). Standardization uses training-split statistics over all valid training frames (`RunningMoments`, NaN ignored). A missing pose becomes 0 after standardization, i.e. the training mean.
- **Inputs on disk:** written once per dataset and split as float16 matrices (`mil_<split>.npy`, with clip offsets), so training doesn't re-read thousands of files.
- **Network** (`GatedAttentionMIL`):
  - embedding `Linear(988, 64)` + ReLU;
  - gated attention `w · (tanh(V h) ⊙ sigmoid(U h))` with V, U: 64 → 64;
  - a softmax over the clip's real frames (padding masked);
  - `Linear(64, 2)` on the weighted average.
- **Training** (`train_selector`):
  - AdamW, lr 1e-3, weight decay 1e-4, batch of 64 clips, unweighted cross-entropy;
  - at most 20 epochs; `ReduceLROnPlateau(0.5, patience 3)`; stop after 10 epochs without a lower hold-out loss; best weights kept;
  - early stopping uses a hold-out of 20% of the selector's own training participants, drawn with `rng([seed, fold])`. It never uses the validation split;
  - `torch.manual_seed(41 + i)`.
- **Cross-fitting:**
  - The training participants are shuffled with seed 41 + i. Each then goes to the group with the fewest clips so far (`participant_folds`).
  - Selector j is trained on the other four groups.
  - Selector j scores its own group's training clips, and all validation and test clips.
  - `scores.npz` for version i holds:
    - for each training clip, the weights from the selector that didn't see it;
    - for each validation and test clip, the mean of the five selectors' weights.

**Tests:**
- the folds are balanced and depend on the seed;
- attention weights sum to 1 and ignore padding;
- on synthetic bags with one label-carrying frame, the trained attention peaks on that frame in more than 50% of held-out bags (chance is 5%).

### 3.3 `src/feature_extraction.py`, `src/datasets.py`, `src/synthetic.py` (§4.2–4.3)

**First pass** (`MediaPipeBackend.first_pass`):
- `read()` on even frames and `grab()` on odd ones.
- The frame hash is `blake2b` (8 bytes) of the full-resolution BGR frame, taken before resizing.
- The longer side is resized to ≤ 640 (`cv2.resize`, default interpolation), as in the preliminary study.
- Pose (lite), then face (`num_faces = 1`, blendshapes and transformation matrix on, default thresholds), on the same image.
- Validity follows `is_frame_valid`, unchanged from the preliminary study: the shoulders are both visible or both not (0.5), and when both are visible, nose landmark 5 lies between them.

Stored per clip (`.npz`):
- `n_frames`, `fps`, `frame_size`;
- per scanned frame: `scanned_idx`, `face`, `pose [S, 32]` (all NaN when no pose), `valid` and `frame_hash`;
- for valid frames: `landmarks [n_valid, 478, 2]` (float32) and `transform [n_valid, 4, 4]`;
- `seconds`.

**Second pass** (`MediaPipeBackend.second_pass`):
- Decodes sequentially with `grab()` and calls `retrieve()` at each selected frame, with no seeking (review fix C1).
- Each frame's hash is checked against the first pass; a mismatch fails the clip (`hash_mismatch`).
- **MediaPipe arm:** the Face Landmarker at full resolution gives 52 blendshapes and 478 × (x, y, z), 1,486 values. They are NaN when no face is found. The blendshape order is checked against `BLENDSHAPE_NAMES`.
- **Learned arm:**
  - The crop is the pixel box of the frame's first-pass landmarks scaled to full resolution: floor of the minimum, ceil of the maximum, clipped to the image, no margin.
  - `EmotiEffLibRecognizer(engine="torch", model_name="enet_b0_8_best_vgaf").extract_features([crop])` returns 1,280 values (asserted). The library resizes the crop to 224 × 224 and normalizes with the ImageNet mean and SD.
- Time per frame is recorded for each arm.
- No background removal, no JPEG round trip and no images written (review fixes C2 and C3).

**Adapters** (`src/datasets.py`), each returning sorted `Clip(dataset, split, clip_id, participant, level, video)` records:
- **EngageNet:**
  - labels from the xlsx/csv files;
  - SNP clips removed, and unknown labels raise an error;
  - videos found by name anywhere under `videos`;
  - participant = the first two `_` parts.
- **DAiSEE:**
  - the clips in `DataSet/<Split>.txt` that also have a label in `Labels/<Split>Labels.csv`, matched by stem, because files are .avi or .mp4 and `TestLabels.csv` repeats the validation clips;
  - level = Engagement;
  - participant = the participant folder (`DataSet/<Split>/<participant>/<clip>/<file>`).
- A clip whose video is missing is kept, with outcome `missing_video`.
- The adapter checks that no participant appears in two splits.

**Synthetic backend** (`src/synthetic.py`, `backend: synthetic`) generates first- and second-pass outputs of the same format from each clip id, with:
- look-away gaps, short clips, clips with no face, and posture shifts;
- a few label-carrying cue frames.

It is used by the tests and `configs/synthetic.yaml`, and reads no video.

**Tests:**
- the feature names (1,520, no duplicates, indicators last);
- the EngageNet and DAiSEE adapters on fake folders (including the test-label quirk and mixed extensions).

Real-video behavior can only be checked after ethics approval (Section 6).

### 3.4 `src/stages.py`: units of each stage

| Stage | Unit | Output | Outcome statuses |
|---|---|---|---|
| `pass1` | clip | `pass1/…/<clip>.npz` | `ok`, `no_valid_frame`, `missing_video`, `timeout`, `error` |
| `selectors` | `norm` per dataset; inputs per split; 25 selectors; 5 score files per dataset | `selectors/<dataset>/…` | Any failure stops the stage, since the learned conditions need every selector |
| `select` | clip with ≥ 1 valid frame | `selections/…/<clip>.json` (video frame indices) | `ok`, `no_velocity_peak`, `no_bocpd_peak`, `no_learned_peak` (the first empty condition, in Table 4.1 order) |
| `pass2` | clip with every selection non-empty | `pass2/…/<clip>.npz`, for the union of frames over all 16 conditions and 5 versions | `ok`, `hash_mismatch`, `timeout`, `error` |
| `assemble` | dataset × split | `features/<dataset>/<split>/…` | |
| `train` | dataset × arm × condition × version × combination, each training the 3 classifiers (1,280 units = 3,840 runs) | `study/predictions/…` | |
| `analyze` | dataset, then both | `analysis/…` | |

**Common clip set** (§4.2.3), per dataset and split: a clip is in it only if pass 1 is `ok`, every condition in every version kept at least one frame, and pass 2 is `ok`. The common set therefore covers both arms. Every clip outside it is listed in `exclusions.csv` with its first failing reason, and `clips.csv` holds, per clip:
- level and participant;
- frames, scanned frames and valid frames;
- **face-loss rate** (share of scanned frames without a face), valid share, and frames with a face that failed the validity check;
- the number of candidate peaks of each content-based rule;
- pass-1 time, the number of pass-2 frames, and pass-2 time per arm.

`outcomes.csv` logs every clip's status in each stage.

The `features/` store has one row per extracted frame of a common clip:
- `mediapipe.npy`: 1,486 face values from pass 2, then the 32 pose values from pass 1. NaN marks a missing value.
- `learned.npy`: 1,280 values.
- `frame_index.csv`: clip, frame, scan position, `pose_missing`, `face_missing`, and per-arm pass-2 seconds.

### 3.5 `src/dataset.py`: feature sets and the fill (§4.3)

- **`load_feature_set(store, split, arm, condition, version)`**
  - Gathers each common clip's selected frames in temporal order: `frames [N, k, d]`, `lengths`, `level`, `participants`, and per-frame `missing` flags.
  - Clips are sorted by id, so every condition evaluates the same clips in the same order.
- **`fill_missing(train, val, test)`**, MediaPipe arm only:
  - A missing value becomes its mean over the training split's real frames of the same feature set, counting only frames where that value is present.
  - Two indicators record whether a frame's pose (no pose in pass 1) and face values (no face in pass 2) were filled, giving 1,520 values.
  - The learned arm has no missing values.

### 3.6 `src/combine.py`: four combinations (§4.5)

- `FrameScaler` holds the per-feature mean and SD over the training clips' real frames, after the fill and before SMOTE; a constant feature gets SD 1.
- Mean and concatenation use the frames as they are. Change and similarities use standardized frames.
- Every operation is masked by `lengths`.
- **mean:** d values.
- **concat:** d·k values, zeros for missing frames.
- **mean_change:** 2d values; the change is 0 when m = 1.
- **mean_selfsim:** d + k(k−1)/2 values:
  - the cosine similarity of each pair is z_i·z_j / (‖z_i‖‖z_j‖ + 1e-12), with pairs in the order (0,1), (0,2), …;
  - a pair involving a missing frame gives 0.

**Tests:**
- the worked examples;
- k = 5 with m = 2;
- m = 1;
- garbage past `lengths` changes nothing;
- the dimensions;
- the scaler ignores padding.

### 3.7 `src/model.py`, `src/training.py`: classifiers (§4.5)

For each feature set:
1. Fill (MediaPipe arm only).
2. Combine.
3. Standardize the combined vectors with the training split (`StandardScaler`).
4. SMOTE (5 neighbors, `random_state = 41 + i`) on the standardized training vectors. The three classifiers share the balanced data.

The classifiers:
- **MLP:**
  - `Linear(d, 64) → ReLU → Linear(64, 32) → ReLU → Linear(32, 2)`;
  - AdamW, lr 1e-3, weight decay 1e-4, batch 64, unweighted cross-entropy, at most 20 epochs;
  - `ReduceLROnPlateau(0.5, patience = 3)` on validation loss, i.e. halved after more than 3 epochs without improvement;
  - stops after 10 epochs without a strictly lower validation loss; the best weights are kept;
  - seeded with 41 + i.
- **SVM:** `SVC(rbf, C = 1, gamma = "scale")`. The score is `decision_function`.
- **RF:** `RandomForestClassifier(100, random_state = 41 + i)`, no depth limit. The score is `predict_proba[:, 1]`.

No class weights and no hyperparameter search. The training functions receive only test vectors, never test labels.

### 3.8 The `train` stage

- Each unit writes three prediction files: `clip_id, split (validation | test), participant, level, y_true, y_pred, score`. They are written atomically, so a unit stopped halfway reruns all three, with identical results.
- At the end of the stage, `study/runs.jsonl` is regenerated from the ledger: one line per run, with its settings, SMOTE counts, epochs, commit, data fingerprint and library versions.

### 3.9 `src/stats.py`, `src/comparisons.py`, `src/analysis.py` (§4.6)

**`stats.py`:**
- exact McNemar (two-sided; one-sided for the replicability count);
- Durkalski et al. (2003): X² = (Σ_k (b_k − c_k))² / Σ_k (b_k − c_k)², with participants as clusters, χ²(1);
- Holm;
- the Dror count (Eq. 4.3);
- `ParticipantBootstrap`: one matrix of 10,000 participant resamples per test split (seed 20261208), shared by every comparison. The difference is Σ_p w_p d_p / Σ_p w_p n_p, in accuracy points;
- metrics: accuracy, macro F1, per-class F1, MCC, the confusion matrix, and the share of levels 0, 1 and 2 predicted Highly-Engaged.

**`comparisons.py`** defines the 594 comparisons per dataset, with A and B as in §4.6.2:
- F1 content vs positional;
- F2 content vs random;
- F3 positional vs random;
- F4 changepoint vs BOCPD;
- F5 k = 3 vs 5, 3 vs 7, 5 vs 7 within each rule;
- F6 SME vs positional;
- F7 each representation vs the mean in each condition;
- F8 learned vs changepoint, BOCPD and random;
- F9 learned arm vs MediaPipe arm.

It also defines the outcome rules, the combined outcome, Tables 4.4 and 4.5 as data, and the generalization rule.

**`analysis.py`** writes to `analysis/<dataset>/`:

| File | Content |
|---|---|
| `metrics_runs.csv`, `metrics_configs.csv` | Every metric per run and split; mean ± SD over versions |
| `best_configuration_ranking.csv`, `best_configuration_test.csv` | Configurations (arm × condition × classifier × combination, 384 per dataset) ranked by mean **validation** macro F1, then by validation accuracy, then by design order. The winner's test metrics |
| `comparisons_by_version.csv` | b, c, two-sided and one-sided McNemar p, Durkalski p, the difference and its 95% and 90% intervals, per comparison and version. Holm is applied within family × scope × version, separately to the McNemar and Durkalski p-values |
| `comparisons.csv` | The outcome of each comparison. Reliable: significant (Holm, McNemar) in all 5 versions with the same sign. Equivalent: 90% CI within [−2, +2] in all 5. Four outcomes. The same outcome computed with Durkalski p-values is reported beside it |
| `durkalski_disagreements.csv` | Comparison-versions where the two tests disagree on significance |
| `combined_outcomes.csv`, `table_4_4_interpretation.csv`, `table_4_5_interpretation.csv` | Families 1–6 and 8, combined over the six cells (≥ 4 and none opposite; a reliable difference smaller than the margin counts as reliable), and the planned interpretation |
| `family7_replicability_counts.csv`, `family7_decisions.csv` | k̂ in both directions per arm × representation × classifier × version (α = 0.05/9); "improves on the mean" requires k̂ ≥ 9 and a reverse count of 0 in every version |
| `full_budget_subset_*.csv` | Families 1–4 and 8 repeated on the test clips where every rule, in every version, kept min(k, n) frames, with subset sizes by class |
| `selection_descriptives_<split>.csv`, `clips_by_level_<split>.csv`, `exclusions_by_level_<split>.csv` | Per condition: frames per clip, clips with fewer than k, positions by fifth of the clip, fill rates, and pass-2 time per clip and arm. Per level: face-loss rate, valid share, and exclusions |
| `summary.json` | Counts, including comparisons tested by family, which should match 18/18/9/9/45/3/144/27 and 48 |

`analysis/generalization/` holds:
- the combined selection outcomes of both datasets;
- each comparison's outcome in both datasets;
- the family-7 decisions in both datasets.

Each row is labeled `general`, `not replicated` or `inconclusive in both`.

The analysis refuses to run unless all runs have predictions (`analysis.allow_incomplete` is for synthetic tests).

---

## 4. Configuration

`configs/study.yaml` says where the data are, how many processes to use, and which EmotiEffNet weights to load. Every design setting is a constant in the code, as Chapter 4 fixes it. `configs/synthetic.yaml` runs the same pipeline on made-up clips. A `study:` block (conditions, combinations, classifiers, versions) can shrink the training grid. It exists for tests only and is recorded in the config hash.

---

## 5. Review fixes kept from the 23 November review

These fixes from the earlier review are kept:
- **C1:** sequential decode with hash checks.
- **C2:** frames stay in memory.
- **C3:** no Pose Landmarker in pass 2.
- **C4:** pass 1 is stored once, and every rule selects from it.
- **C5:** persistent workers with a timeout.
- **C6:** explicit `FEATURE_NAMES`.
- **C7:** the common set is computed at assembly.
- **C8:** no class weights anywhere.
- **C9:** validation and test predictions with `level`, plus MCC.
- **C10:** the MLP takes a precomputed vector.
- **C12:** one process per worker, with feature stores cached.
- **C14:** smoothing has the right length for short runs.

C11 (new analysis) and C13 (environment) are superseded by Sections 3.9 and 4.

---

## 6. Verification and run order

**Now (synthetic only):**
```
conda run -n thesis-engagenet python -m pytest -m "not slow"     # unit tests, about a minute
conda run -n thesis-engagenet python -m pytest -m slow           # end-to-end, a few minutes
```
The end-to-end tests:
- run the whole pipeline on made-up clips;
- kill it with SIGKILL at random moments, resume, and require identical results and no unit left undone. Most sessions are killed 0–4 s after finishing their first unit, so kills land inside every stage. Every fourth is killed at a random time, so kills also land during start-up and between stages;
- check that one Ctrl+C stops cleanly;
- check that `--status` and the progress log continue from the units already done;
- check that a changed config refuses to continue.

**After ethics approval, in this order:**
1. Pin `environment.yml` to the versions on the computer that will run the study, and commit.
2. **Landmark check (§4.3):** 100 random selected frames per split and dataset, overlaid and rated by eye. It needs only pass 1 and selection: `--until select`. It is not yet scripted (next round).
3. The full run: `python scripts/run_pipeline.py --config configs/study.yaml`. `--until assemble` finishes extraction first, if wanted.
4. Log the run in `docs/experiments.md`.

**Storage:**
- Pass 1 keeps each valid frame's 2-D landmarks, about 0.6 MB per clip, so about 12 GB for both datasets.
- Selector inputs take about 2 bytes × 988 per valid frame.
- Pass 2 keeps up to about 70 frames per clip (the union over 16 conditions and 5 versions). Plan about 30 GB free.

---

## 7. Open details and how the code settles them

These are choices Chapter 4 doesn't fix. Each is a protocol decision, so it should be confirmed **before any real test prediction is analyzed**.

| # | Detail | Code's resolution | Manuscript |
|---|---|---|---|
| 1 | BOCPD scoring range | Frames with L valid frames before them and at least L from them onward in their run: 0-based t ∈ [L, r − L]. A run needs 2L = 14 frames; 13 give no candidate, 14 give one (frame L + 1) | Suggest CH4:208: "...only if at least L valid frames of its own run lie before it and L from it onward" instead of "on each side" |
| 2 | Run-length cap | Run lengths beyond 50 are dropped and the rest renormalized (as in the defended illustration code) | Fine as is |
| 3 | PCA details | SVD of the clip's centered 956-value landmark matrix; SD with ddof 0; components independent (D45) | Fine as is |
| 4 | Edge frames and short runs | `find_peaks` never returns a run's first or last frame. A run of one frame has velocity 0. Smoothing restarts in each run | Fine as is (same as the preliminary study on single-run clips) |
| 5 | Which frames the training mean is taken over | Each feature set's training-split real frames where the value is present. All 32 pose values count as missing when no pose is detected | Could add "over the training frames of the same condition" |
| 6 | Learned-selector details | 20% of the selector's own training participants for early stopping; groups balanced by clip count, redrawn per version; embedding and attention 64; missing pose = training mean; frames chosen from attention peaks within runs, like the content rules | Could add the hold-out share |
| 7 | EmotiEffNet weights | `enet_b0_8_best_vgaf`, the library's default B0 model. The library describes its models as pretrained on VGGFace2 and fine-tuned on AffectNet. The `_vgaf` suffix suggests the checkpoint chosen on VGAF, which its README doesn't state; the other B0 options are `enet_b0_8_best_afew` and `enet_b0_8_va_mtl` | **Choose and name the model in §4.3** |
| 8 | Crop | Tight landmark box, no margin, not squared. The library resizes it to 224 × 224, as in its own face-crop pipeline | Fine as is |
| 9 | Best configuration | Includes the feature arm (384 configurations per dataset). Ties are broken by validation accuracy, then design order | §4.6.6 lists condition, combination and classifier; **add "and feature arm"** |
| 10 | Durkalski disagreement | Each test is Holm-adjusted within its family separately; a disagreement is significant under one and not the other, in the same version. The outcome under Durkalski is also reported | Could state this |
| 11 | Equivalence bounds | The 90% CI must lie within [−2, +2], bounds included | Fine as is |
| 12 | Learned > random | Table 4.5 has no row for it; reported as "no planned interpretation" | Consider adding a row |
| 13 | Failed clips | A clip that errors or times out is retried once, then leaves the common set with that reason | Fine as is |
| 14 | DAiSEE participant and frame rate | Participant = participant folder. The frame rate is read from each file and recorded; nothing depends on it | Fine as is |
| 15 | Full-budget subset re-test | The subset differs by budget, so Holm is applied within family × arm × version among that budget's comparisons. Intervals use the same participant resamples, restricted to the subset's clips | Could state this |

---

## 8. What I check when I review a module

- It does what the manuscript section says, and every test above is present and passes.
- No test label reaches training or selection, and validation alone chooses the best configuration and stops the MLP.
- Seeds and versions are paired correctly, and a stopped-and-continued run gives identical output.
- Edge cases: n = 0, n ≤ k, m = 1, runs shorter than 14, and garbage past `lengths`.
- No images on disk, no clip read before ethics approval, and nothing under `data/` or `artifacts/` committed.
