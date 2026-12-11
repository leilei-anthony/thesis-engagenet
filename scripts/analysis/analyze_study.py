"""Runs the analysis stage only, after training is complete.

    python scripts/analysis/analyze_study.py --config configs/study.yaml

The same as ``scripts/run_pipeline.py --only analyze``. Results are written to
``<run_dir>/analysis/``.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from run_pipeline import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] + ["--only", "analyze"]))
