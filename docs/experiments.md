# Experiment Log

Run log for real runs. Synthetic test runs are not logged here.

## Main study (Chapter 4)

### Protocol

Every entry must hold to these rules, or say explicitly where it departs from them:

- **One command.** `python scripts/run_pipeline.py --config configs/study.yaml`, from a clean commit. The run records the commit, config hash, library versions and data fingerprint, and refuses to continue if any of them changes. Record the `run_dir`.
- **Design fixed in code.** 16 selection conditions, 2 feature arms, 4 combinations, 3 classifiers, 5 versions (seeds 42–46), 2 datasets: 3,840 runs. Nothing is tuned.
- **Common clip set.** Every condition, version and arm is trained and evaluated on the same clips per dataset and split (`<run_dir>/features/<dataset>/<split>/common_clips.txt`). Exclusions are listed by reason and level.
- **Analysis.** Families 1–9 (1,188 comparisons), reliable / equivalent / combined outcomes, replicability and generalization as in §4.6. Results go to `<run_dir>/analysis/`. The best configuration is chosen on validation only.
- **Ethics.** No clip is processed before approval. Landmark overlays and frames are never published or committed.

### Entry template

```markdown
### YYYY-MM-DD: <short title>

- **Command:** `python scripts/run_pipeline.py --config configs/study.yaml`
- **Run folder / commit:** `<run_dir>`, `<commit>`
- **Extraction:** clips per split, exclusions by reason, pass-1 and pass-2 time
- **Results:** where the analysis files are; the best configuration per dataset; anything surprising
- **Notes:** interruptions, failed units, departures from the protocol
```

### Runs

None yet (waiting for ethics approval).

---

## Preliminary study (ICCE 2026, code at tag `prelim-icce2026`)

Pre-remediation runs are in [archive/docs/EXPERIMENTS.md](../archive/docs/EXPERIMENTS.md). Those were computed on mismatched evaluation sets and should not be compared with entries here.

### Protocol

Every entry must hold to these rules, or say explicitly where it departs from them:

- **Common video set.** All sampling conditions are trained and evaluated on the same clips (`--restrict_to_common`; 2,719 train / 867 validation / 2,005 test). See [methodology §3.4.2](methodology-and-results.md#342-the-evaluation-set-confound).
- **Seeded.** LSTM/MLP report mean ± SD over seeds 42–46. SVM/RF are deterministic (`random_state=42`) and run once.
- **Task.** Threshold 3 (`{0,1,2}` vs `{3}`), unweighted, ≤20 epochs, unless the entry says otherwise.
- **Sampling methods.** `targeted` (SME), `3-changepoint`, `5-changepoint`, `7-changepoint`. BOCPD is not implemented.
- **Outputs.** The sweep driver writes `artifacts/ablation_threshold3_<tag>.txt`, `..._<tag>_manifest.jsonl` and `predictions_threshold3_<tag>/`. Record the tag.

### Entry template

```markdown
### YYYY-MM-DD: <short title>

- **Command:** `python scripts/experiments/run_ablation_threshold3.py ...`
- **Tag / artifacts:** `<tag>`: artifacts/ablation_threshold3_<tag>.txt
- **Hyperparameters:** model, readout, epochs, lr, batch size, SMOTE on/off, seeds
- **Results:** accuracy, macro F1, per-class F1, PCC, MSE, class-wise MSE
- **Confusion matrix:** path or inline table
- **Notes:** what changed and why; anything surprising
```

### Runs

### Threshold 3 main sweep, seed sweep, readout ablation (reported 2026-08-06)

- **Commands:** the three `run_ablation_threshold3.py` invocations in the README pipeline at tag `prelim-icce2026` (`--smote both`; `--tag seeds`; `--tag readout`).
- **Tag / artifacts:** `common`, `seeds`, `readout`: `artifacts/ablation_threshold3_{common,seeds,readout}.txt` with their manifests and prediction dumps.
- **Results:** full tables are in [methodology §4](methodology-and-results.md#4-results-and-discussion). Best cell is 3-changepoint SVM at 0.7017 accuracy. Significance tests are in §4.2–§4.4, the readout ablation in §4.5, SMOTE in §4.6.
