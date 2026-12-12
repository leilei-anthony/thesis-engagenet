"""The eight stages of the pipeline, one module each, and their units of work.

    pass1 -> cues -> selectors -> select -> pass2 -> assemble -> train -> analyze

Every stage registers its units in the ledger and runs those not yet done
(``runner.run_units``). A stage is marked complete in the ledger when all its units are
done or have failed twice; a complete stage is never revisited unless the user asks for
it (``--retry_failed`` or ``--redo``), so later stages always build on fixed inputs.
Each stage's results depend only on its own module and the modules it imports, which is
what its code lock covers (``codelock.py``). Everything a run writes is under its
``run_dir``:

    run_dir/state.sqlite, progress.log, design.json, control.json, live.json
    run_dir/clips/<dataset>_<split>.csv
    run_dir/pass1/<dataset>/<split>/<clip>.npz
    run_dir/cues/<dataset>/{thresholds.json, <split>_values.npz, <split>_flags.npz}
    run_dir/selectors/<dataset>/{norm.npz, mil_<split>.npy, mil_<split>_clips.npz}
    run_dir/selectors/<dataset>/v<i>/{fold<j>.pt, fold<j>_scores.npz, scores.npz}
    run_dir/selections/<dataset>/<split>/<clip>.json
    run_dir/pass2/<dataset>/<split>/<clip>.npz
    run_dir/features/<dataset>/<split>/{mediapipe.npy, learned.npy, crops48.npy,
                                        learned_occluded.npy (test), frame_index.csv,
                                        selections.json, clips.csv, common_clips.txt,
                                        exclusions.csv, outcomes.csv}
    run_dir/study/predictions/<dataset>/<arm>/<condition>/<classifier>__<combination>/v<i>.csv
    run_dir/study/runs.jsonl
    run_dir/analysis/<dataset>/..., run_dir/analysis/generalization/...
"""

from stages.common import STAGES, Context

# Module of each stage, relative to src/, whose ``run(ctx)`` runs it. The code lock of a
# stage starts from this module.
STAGE_MODULES = {stage: f"stages.{stage}" for stage in STAGES}

# Ledger names of each stage's unit groups, for --status, --retry_failed and --redo.
LEDGER_STAGES = {"pass1": ["pass1"], "cues": ["cues.values", "cues.flags"],
                 "selectors": ["selectors.norm", "selectors.data", "selectors.train", "selectors.scores"],
                 "select": ["select"], "pass2": ["pass2"], "assemble": ["assemble"],
                 "train": ["train"], "analyze": ["analyze", "analyze.generalization"]}

# Folders of the run that hold each stage's outputs. --redo moves them aside.
STAGE_DIRS = {"pass1": ["pass1"], "cues": ["cues"], "selectors": ["selectors"],
              "select": ["selections"], "pass2": ["pass2"], "assemble": ["features"],
              "train": ["study"], "analyze": ["analysis"]}

assert tuple(LEDGER_STAGES) == STAGES == tuple(STAGE_DIRS)


def stage_function(stage):
    """The ``run(ctx)`` of a stage. Imported on demand, so that the main process loads
    only the stages it runs."""
    import importlib

    return importlib.import_module(STAGE_MODULES[stage]).run


def training_design(ctx):
    from stages.train import training_design as design

    return design(ctx)


__all__ = ["STAGES", "STAGE_MODULES", "LEDGER_STAGES", "STAGE_DIRS", "Context", "stage_function",
           "training_design"]
