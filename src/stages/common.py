"""What every stage needs to run: the context, file names, and a helper that runs one
group of units with its own progress bar.

This module only schedules work and names files. It never computes a result, so it is
not part of any stage's code lock (see ``codelock.py``). Anything that decides what a
stage computes, such as which clips enter it, lives in the stage's own module or in
``stages/clipsets.py``.
"""

from pathlib import Path

from checkpoint import DONE, FAILED
from runner import run_units

STAGES = ("pass1", "cues", "selectors", "select", "pass2", "assemble", "train", "analyze")


def safe_name(clip_id):
    return clip_id.replace("/", "_").replace("\\", "_")


class Context:
    """What every stage needs: the config, the run folder, the ledger, the clip lists,
    progress, the stop flag and the pause control."""

    def __init__(self, config, repo_root, run_dir, ledger, clips, progress=None, stop=None,
                 control=None):
        self.config = config
        self.repo_root = Path(repo_root)
        self.run_dir = Path(run_dir)
        self.ledger = ledger
        self.clips = clips                    # {dataset: {split: [Clip]}}
        self.progress = progress
        self.stop = stop
        self.control = control
        self.datasets = list(config["datasets"])

    def rel(self, *parts):
        return str(Path(*parts))

    def path(self, rel):
        return self.run_dir / rel

    @property
    def workers(self):
        return int(self.config.get("workers", 0))

    @property
    def train_workers(self):
        return int(self.config.get("train_workers", self.workers))

    @property
    def threads(self):
        return int(self.config.get("threads_per_worker", 1))

    def study(self, name, default):
        value = self.config.get("study", {}).get(name)
        return default if value in (None, "all") else value


def run_stage_units(ctx, stage, label, tasks, fn, init=None, init_args=(), workers=None,
                    timeout=None, unit="units", weight=1, index=None):
    """Runs one group of units with its own progress bar. Returns the number of units
    still failed after their retry."""
    ctx.ledger.add(stage, list(tasks))
    counts = ctx.ledger.counts(stage)
    if ctx.progress is not None:
        ctx.progress.begin_stage(index or STAGES.index(stage.split(".")[0]) + 1, len(STAGES),
                                 stage, label, counts["total"] * weight, counts[DONE] * weight,
                                 counts[FAILED], unit, weight=weight)
    try:
        return run_units(stage, tasks, fn, ctx.ledger, ctx.progress, ctx.stop,
                         workers=ctx.workers if workers is None else workers, timeout=timeout,
                         init_path=init, init_args=init_args, threads=ctx.threads,
                         control=ctx.control)
    finally:
        if ctx.progress is not None:
            ctx.progress.end_stage()


def unit_infos(ledger, stage):
    """key -> {"status", "info", "message"} for every unit of a stage."""
    return {row["key"]: row for row in ledger.infos(stage)}
