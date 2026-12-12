# Agent Guidelines - Thesis EngageNet Project

Welcome to the `thesis-engagenet` workspace! This file contains development guidelines and architecture patterns to ensure consistency when working on the deep learning training pipeline.

## Core Guidelines

1. **Environment Consistency**:
   - Always run commands and python scripts using the `thesis-engagenet` conda environment:
     ```bash
     conda run -n thesis-engagenet python <script.py>
     ```
   - Run scripts from the repo root (for example `python scripts/run_pipeline.py --config configs/study.yaml`). See [README.md](README.md) for the layout and pipeline, and [docs/implementation-spec.md](docs/implementation-spec.md) for how the code implements Chapter 4.

2. **Selection conditions and data**:
   - The 16 selection conditions are `selection.CONDITIONS` (`sme3`, `pos3/5/7`, `rand3/5/7`, `cp3/5/7`, `bocpd3/5/7`, `learned3/5/7`). Feature sets are loaded with `dataset.load_feature_set`; the dataset adapters (EngageNet, DAiSEE) are in `src/datasets.py`.
   - Do not hardcode paths. Paths come from the config (`configs/study.yaml`); design settings are constants fixed by Chapter 4.
   - **Ethics:** the study is approved (11 December 2026). Real clips are read only through a config with `ethics_approval:` set. Test code changes with `configs/synthetic.yaml`, and the real pipeline with `configs/smoke.yaml`. Never publish or commit frames, landmark overlays or the 48 × 48 crops.

3. **Label Handling**:
   - Correctly map the labels:
     - `Not-Engaged` -> `0` (Completely Disengaged)
     - `Barely-engaged` -> `1` (Barely Engaged)
     - `Engaged` -> `2` (Engaged)
     - `Highly-Engaged` -> `3` (Highly Engaged)
   - The task is binary: Highly-Engaged (level 3) against levels 0–2. The share of each lower level predicted Highly-Engaged is reported.
   - Filter out `SNP(Subject Not Present)` from every split.

4. **Experiment Logs**:
   - Always document real runs in [docs/experiments.md](docs/experiments.md), following its protocol and entry template.
   - Pre-remediation material (before the ICCE study's corrected protocol) is only in git history, at commit `f0d514a`. Do not cite it.
