# thesis-engagenet

Student engagement detection from video. The thesis asks how much **which frames** reach a classifier matters: five frame-selection rules (positional, random, velocity peaks, Bayesian online changepoints, and a learned attention selector) at 3, 5 and 7 frames, plus Start-Middle-End, on EngageNet and DAiSEE. The task is Highly-Engaged (level 3) against levels 0–2. Chapter 4 of the manuscript (`dlsu-manuscript/`) is the design, and [docs/implementation-spec.md](docs/implementation-spec.md) says how the code implements it.

The preliminary study (ICCE 2026, [paper/](paper/)) used earlier code, kept at the git tag `prelim-icce2026`.

> **Ethics gate.** No clip may be processed, not even for a smoke test, before ethics approval. Until then the code is tested on made-up clips only (`configs/synthetic.yaml`).

## Setup

```bash
conda env create -f environment.yml
conda activate thesis-engagenet
```

Data are not tracked. The default config expects:

```
data/
├── raw_videos/{Train,Validation,Test}/*.mp4     EngageNet clips
├── labels/                                      {train,validation}_engagement_labels.xlsx, test_engagement_labels.csv
└── DAiSEE/{DataSet,Labels}/                     DAiSEE as distributed
```

Edit `configs/study.yaml` if your data live elsewhere. The MediaPipe models are downloaded to `assets/` on first use.

## Running the study

One command runs everything, for both datasets:

```bash
python scripts/run_pipeline.py --config configs/study.yaml
```

```
pass1 → selectors → select → pass2 → assemble → train (3,840 runs) → analyze
```

- **Stop at any time.** Press Ctrl+C once to let the running units finish, or twice to stop at once. Closing the terminal, shutting down the computer or a power cut are also safe.
- **Continue** by running the same command again. Only the work that was in progress is redone, and the results are the same as if it had never stopped.
- **Progress.** Bars show the current stage, its done/total, failures and time left, and they continue from the work already done. Progress is also written to `<run_dir>/progress.log`.
- **Status.** `--status` shows what is done and what failed, without running anything.
- **Partial runs.** `--until assemble` stops after extraction, `--dry_run` prints the design's size, and `--only <stage>` runs one stage.
- **Locked to its inputs.** The run refuses to continue if the code (`src/`, `scripts/`, `configs/`, `environment.yml`), the config, a library version or the data changed since it started. Commit before starting. Only `run_dir`, `workers` and `train_workers` may change between sessions, since they don't affect the results; so the run folder can be moved, or the number of processes lowered.
- **Unattended runs.** A sleeping computer pauses the run. To keep it awake, use `caffeinate -i python scripts/run_pipeline.py ...` on macOS, or set the Windows power plan to never sleep.

Everything the run writes goes to `run_dir` (default `artifacts/runs/main`), which is never committed. Results end up in `<run_dir>/analysis/`.

## Tests

```bash
python -m pytest -m "not slow"   # unit tests on synthetic signals, about a minute
python -m pytest -m slow         # whole pipeline on made-up clips, with kills and resumes; a few minutes
```

## Layout

```
src/                 selection.py (the five rules), selector_mil.py (learned selector),
                     feature_extraction.py (MediaPipe + EmotiEffNet passes), datasets.py (EngageNet, DAiSEE),
                     dataset.py (feature sets, training-mean fill), combine.py, model.py, training.py,
                     stats.py, comparisons.py, analysis.py, stages.py, runner.py, checkpoint.py,
                     synthetic.py (made-up clips for tests)
scripts/run_pipeline.py      the one command
scripts/{extraction,experiments,analysis}/   wrappers that run part of the pipeline
configs/             study.yaml (the real run), synthetic.yaml (tests)
tests/               pytest, synthetic data only
assets/              MediaPipe face and pose landmarker models
docs/                implementation-spec.md, experiments.md (run log), methodology-and-results.md (preliminary study)
dlsu-manuscript/     the thesis manuscript (LaTeX)
paper/               the ICCE 2026 paper (LaTeX)
data/, artifacts/    local only, never committed
```
