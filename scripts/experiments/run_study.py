"""Runs the training stage only (3,840 runs), after extraction is complete.

    python scripts/experiments/run_study.py --config configs/study.yaml
    python scripts/experiments/run_study.py --config configs/study.yaml --dry_run   # the size of the design

The same as ``scripts/run_pipeline.py --only train``, with the same run folder, ledger
and stop-and-continue behavior.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from run_pipeline import main  # noqa: E402

if __name__ == "__main__":
    args = sys.argv[1:]
    sys.exit(main(args if "--dry_run" in args or "--status" in args else args + ["--only", "train"]))
