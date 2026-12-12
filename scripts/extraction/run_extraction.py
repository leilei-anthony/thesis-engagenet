"""Runs the extraction stages only (pass1, cues, selectors, select, pass2, assemble).

    python scripts/extraction/run_extraction.py --config configs/study.yaml

The same as ``scripts/run_pipeline.py --until assemble``: it shares the run folder, the
ledger and the stop-and-continue behavior, so the full pipeline can later continue from
where this stopped. Other options (--status, --retry_failed, --redo, --no_progress) pass through.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from run_pipeline import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] + ["--until", "assemble"]))
