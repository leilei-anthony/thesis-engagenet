# thesis-engagenet

Student engagement detection from video. The thesis asks how much **which frames** reach a classifier matters: five frame-selection rules (positional, random, velocity peaks, Bayesian online changepoints, and a learned attention selector) at 3, 5 and 7 frames, plus Start-Middle-End, on EngageNet and DAiSEE. The task is Highly-Engaged (level 3) against levels 0–2. Chapter 4 of the manuscript (`dlsu-manuscript/`) is the design, and [docs/implementation-spec.md](docs/implementation-spec.md) says how the code implements it.

The preliminary study (ICCE 2026, [papers/icce2026/](papers/icce2026/)) used earlier code, kept at the git tag `prelim-icce2026`.

> **Ethics.** The study is approved (11 December 2026). No image of a participant may appear in any publication, and landmark overlays, frames and the 48 × 48 face crops stay on this computer.

## Setup

```bash
conda env create -f environment.yml
conda run -n thesis-engagenet python -m pip install --no-deps emotiefflib==1.1.1
conda activate thesis-engagenet
```

EmotiEffLib is installed without its dependencies because it asks for `opencv-python`, which would overwrite the `opencv-contrib-python` that MediaPipe needs (see the comment in `environment.yml`).

Data are not tracked. Both datasets are read, as distributed, from the paths in `configs/study.yaml` (edit them if your data live elsewhere):

```
EmotiW_2023_EngageNet/
├── {Train,Validation,Test}/*.mp4                EngageNet clips
└── {train,validation}_engagement_labels.xlsx, test_engagement_labels.csv
DAiSEE/
├── DataSet/
└── Labels/
```

The MediaPipe models are downloaded to `assets/`, and the EmotiEffNet weights to `~/.emotiefflib/`, on first use, before any worker starts.

## Running the study

One command runs everything, for both datasets:

```bash
python scripts/run_pipeline.py --config configs/study.yaml
```

```
pass1 → cues → selectors → select → pass2 → assemble → train (3,840 runs) → analyze
```

- **Stop at any time.** Press Ctrl+C once to let the running units finish, or twice to stop at once. Closing the terminal, shutting down the computer or a power cut are also safe.
- **Continue** by running the same command again. Only the work that was in progress is redone, and the results are the same as if it had never stopped.
- **Progress.** Bars show the current stage, its done/total, failures and time left, and they continue from the work already done. Progress is also written to `<run_dir>/progress.log`.
- **Monitor and pause.** `python scripts/monitor.py --config configs/study.yaml` opens a page in the browser (this computer only) with each stage's progress, the workers, CPU and memory, exclusions and failures, and buttons to **Pause** (running units finish, nothing new starts), **Pause now** (the workers are suspended at once), **Resume** and **Stop**. From a second terminal, `--control pause|freeze|resume|stop` does the same. Pausing never changes the results.
- **Status.** `--status` shows what is done and what failed, without running anything.
- **Partial runs.** `--until assemble` stops after extraction, `--dry_run` prints the design's size, and `--only <stage>` runs one stage.
- **Redoing work.** `--retry_failed <stage>` gives a stage's failed units new attempts, and `--redo <stage>` runs a stage again from the start, for example after fixing its code. Both also redo the later stages that have started, move the old outputs to `<run_dir>/superseded/`, and ask first (`--yes` skips the question).
- **Locked to its inputs.** The run refuses to continue if the config, a library version or the data changed since it started. Each stage is also locked to its own code, from when it started: a fix to the analysis blocks only the analysis, which `--redo analyze` then runs again without re-extracting. Commit before starting: uncommitted code is refused (`--allow_dirty` only works with test configs). Only `run_dir`, `workers` and `train_workers` may change between sessions, since they don't affect the results; so the run folder can be moved, or the number of processes lowered.
- **Starting.** A new run refuses to start while a labeled clip has no video, unless `--allow_missing_videos` is given (those clips are then excluded).
- **Unattended runs.** A sleeping computer pauses the run, and the sleep doesn't count toward any clip's timeout. To keep it awake, use `caffeinate -i python scripts/run_pipeline.py ...` on macOS, or set the Windows power plan to never sleep.

Everything the run writes goes to `run_dir` (default `artifacts/runs/main`), which is never committed. Results end up in `<run_dir>/analysis/`.

## Tests

```bash
python -m pytest -m "not slow"   # unit tests on synthetic signals, a few minutes
python -m pytest -m slow         # whole pipeline on made-up clips, with kills, resumes and pauses; about half an hour
```

The smoke test runs the real pipeline on a few clips on disk, then checks it:

```bash
python scripts/run_pipeline.py --config configs/smoke.yaml --allow_dirty --allow_missing_videos
python scripts/smoke_check.py --config configs/smoke.yaml
```

## Layout

```
src/                 selection.py (the five rules), selector_mil.py (learned selector),
                     feature_extraction.py (MediaPipe + EmotiEffNet passes), datasets.py (EngageNet, DAiSEE),
                     dataset.py (feature sets, training-mean fill), combine.py, model.py, training.py,
                     cues.py (the five visible cues), stats.py, comparisons.py, analysis.py,
                     synthetic.py (made-up clips for tests), tables.py (reading CSVs with text ids)
src/stages/          one module per stage, with common.py and clipsets.py
src/                 run machinery: runner.py, checkpoint.py, codelock.py (per-stage code locks),
                     control.py (pause), live.py (live.json), runlock.py (one run per run folder),
                     workers.py
scripts/run_pipeline.py      the one command
scripts/monitor.py           the browser monitor
scripts/smoke_check.py       checks of the smoke run on real clips
scripts/landmark_check.py    the landmark check of §4.3, after --until select
scripts/explain_classifiers.py   what the classifiers use (§4.6.11), after the run has finished
scripts/{extraction,experiments,analysis}/   wrappers that run part of the pipeline
configs/             study.yaml (the real run), smoke.yaml (a few real clips), synthetic.yaml (tests)
tests/               pytest, synthetic data only
assets/              MediaPipe face and pose landmarker models
docs/                implementation-spec.md, experiments.md (run log), methodology-and-results.md (preliminary study)
dlsu-manuscript/     the thesis manuscript (LaTeX), with its ethics forms, notes and the three published papers
papers/icce2026/     the ICCE 2026 paper (LaTeX) and its presentation
milestones/          finished deliverables, kept for the record: the OCE (Oct 2026), the proposal defense
                     (Nov 2026: deck, storyboard, figures, panel report, manuscript diffs, revisions form),
                     the NAIST application abstract and the MSLABS4 meeting notes
data/, artifacts/    local only, never committed
```

The manuscript as it stood after the proposal defense, with its dated snapshots (`dlsu-manuscript/versions/`), is at the git tag `proposal-defended`. Pre-remediation code and results are at commit `f0d514a`.
