"""Runs the whole study with one command, and continues where it stopped.

    python scripts/run_pipeline.py --config configs/study.yaml

Stages, for both datasets, in order:

    pass1 -> selectors -> select -> pass2 -> assemble -> train (3,840 runs) -> analyze

Stop it at any time: Ctrl+C (once: finish the running units; twice: stop now), closing
the terminal, shutting down, or a power cut. Run the same command again to continue.
Only the units that were running when it stopped are redone, and the results are the
same as those of a run that never stopped.

Other uses:
    --status            what is done, what failed, and the time left, without running
    --until pass2       stop after a stage (for example, finish extraction first)
    --dry_run           print the design (conditions, runs, comparisons) and the clip
                        counts, without running anything

The run is locked to the code, config, libraries and data it started with. If any of
them changed, it refuses to continue and says what changed. Only run_dir, workers and
train_workers may change between sessions, since they don't affect the results.

Exit codes: 0 done (or stopped after --until), 1 a stage couldn't go on (see --status),
2 the run can't continue (changed inputs, or a missing earlier stage), 3 stopped by the user.
"""

import argparse
import json
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

import pandas as pd  # noqa: E402
import yaml  # noqa: E402

from checkpoint import (  # noqa: E402
    DONE, FAILED, Ledger, ManifestMismatch, atomic_write_csv, atomic_write_json,
    build_manifest, check_or_record_manifest, file_sha256, remove_temp_files,
)
from datasets import SPLITS, all_clips, check_participants_disjoint, fingerprint, resolve_path  # noqa: E402
from runner import Progress, StopFlag, StopRequested  # noqa: E402
from stages import LEDGER_STAGES, STAGE_FUNCTIONS, STAGES, Context, training_design  # noqa: E402

EXIT_ERROR = 1
EXIT_STOPPED = 3


def load_config(path):
    config = yaml.safe_load(Path(path).read_text())
    config.setdefault("backend", "mediapipe")
    if config["backend"] == "mediapipe":
        models = config.setdefault("models", {})
        for key in ("face_landmarker", "pose_landmarker"):
            models[key] = str(resolve_path(models[key], REPO_ROOT))
    return config


def design_summary(config):
    """The size of the design, from the code (Chapter 4)."""
    from comparisons import FAMILY_SIZES, planned_comparisons
    from selection import CONDITIONS

    class _Ctx:
        datasets = list(config["datasets"])

        def study(self, name, default):
            value = config.get("study", {}).get(name)
            return default if value in (None, "all") else value

    groups, classifiers = training_design(_Ctx())
    per_dataset = len(planned_comparisons())
    return {
        "datasets": list(config["datasets"]),
        "conditions": len(CONDITIONS),
        "training_groups": len(groups),
        "training_runs": len(groups) * len(classifiers),
        "comparisons_per_dataset": per_dataset,
        "comparisons_total": per_dataset * len(config["datasets"]),
        "family_sizes_per_dataset_and_arm": {f: n for f, n in FAMILY_SIZES.items() if f != 9},
        "family9_per_dataset": FAMILY_SIZES[9],
        "selectors_per_dataset": 25,
    }


def list_all_clips(config):
    clips = {}
    for name, cfg in config["datasets"].items():
        clips[name] = all_clips(name, cfg, REPO_ROOT)
        check_participants_disjoint(clips[name])
    return clips


def data_fingerprint(config, clips):
    out = {name: fingerprint(name, cfg, REPO_ROOT, clips[name])
           for name, cfg in config["datasets"].items()}
    if config["backend"] == "mediapipe":
        for key in ("face_landmarker", "pose_landmarker"):
            out[f"model:{key}"] = file_sha256(config["models"][key])
    return out


def print_status(ledger):
    manifest = ledger.get_meta("manifest")
    if manifest is None:
        print("This run has not started yet.")
        return
    started = ledger.get_meta("started")
    print(f"Run started {time.strftime('%Y-%m-%d %H:%M', time.localtime(started))}, "
          f"commit {(manifest['code']['commit'] or 'unknown')[:10]}")
    complete = set(ledger.get_meta("complete_stages", []))
    for i, stage in enumerate(STAGES, 1):
        mark = "complete" if stage in complete else ""
        print(f"\n{i}. {stage} {mark}")
        for name in LEDGER_STAGES[stage]:
            counts = ledger.counts(name)
            if counts["total"] == 0:
                print(f"   {name}: not started")
                continue
            remaining = counts["pending"] + counts["running"]
            per_unit = ledger.seconds_per_unit(name)
            eta = ""
            if remaining and per_unit:
                hours = remaining * per_unit / 3600
                eta = f", about {hours:.1f} h left" if hours >= 1 else f", about {hours * 60:.0f} min left"
            print(f"   {name}: {counts[DONE]}/{counts['total']} done, {counts[FAILED]} failed{eta}")
            for failure in ledger.failures(name)[:5]:
                message = (failure["message"] or "").strip().splitlines()
                print(f"      failed: {failure['key']}: {message[-1] if message else ''}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--config", default=str(REPO_ROOT / "configs" / "study.yaml"))
    parser.add_argument("--status", action="store_true")
    parser.add_argument("--dry_run", action="store_true")
    parser.add_argument("--until", choices=STAGES)
    parser.add_argument("--only", choices=STAGES, help="run one stage (its inputs must be complete)")
    parser.add_argument("--allow_dirty", action="store_true",
                        help="allow uncommitted code edits (synthetic tests only)")
    parser.add_argument("--no_progress", action="store_true", help="no progress bars (logs still written)")
    args = parser.parse_args(argv)

    config = load_config(args.config)
    run_dir = resolve_path(config["run_dir"], REPO_ROOT)

    if args.dry_run:
        summary = design_summary(config)
        print(json.dumps(summary, indent=1))
        try:
            clips = list_all_clips(config)
            for name in clips:
                for split in SPLITS:
                    found = clips[name][split]
                    missing = sum(1 for c in found if c.video is None)
                    print(f"{name} {split}: {len(found)} clips, {missing} without a video")
        except (OSError, KeyError, ValueError) as error:
            print(f"(clip lists not available: {error})")
        return 0

    run_dir.mkdir(parents=True, exist_ok=True)
    ledger = Ledger(run_dir / "state.sqlite")
    if args.status:
        print_status(ledger)
        return 0

    if config["backend"] == "mediapipe":
        from feature_extraction import ensure_mediapipe_models

        ensure_mediapipe_models(config["models"]["face_landmarker"], config["models"]["pose_landmarker"])
    clips = list_all_clips(config)
    manifest = build_manifest(config, REPO_ROOT, data_fingerprint(config, clips))
    try:
        resumed = check_or_record_manifest(ledger, manifest, allow_dirty=args.allow_dirty)
    except ManifestMismatch as error:
        print(f"Can't continue: {error}", file=sys.stderr)
        return 2
    removed = remove_temp_files(run_dir)
    reset = ledger.reset_interrupted()
    missing = ledger.verify_outputs(run_dir)
    if resumed:
        print(f"Continuing the run in {run_dir}: {reset} interrupted units will be redone"
              + (f", {missing} with missing outputs" if missing else "")
              + (f", {removed} partial files removed" if removed else "") + ".")
    else:
        print(f"Starting a new run in {run_dir}.")
        atomic_write_json(run_dir / "design.json", design_summary(config))
        for name in clips:
            for split in SPLITS:
                atomic_write_csv(run_dir / "clips" / f"{name}_{split}.csv",
                                 pd.DataFrame([c.as_dict() for c in clips[name][split]]))

    stop = StopFlag().install()
    progress = Progress(run_dir / "progress.log", len(STAGES), enabled=not args.no_progress)
    ctx = Context(config, REPO_ROOT, run_dir, ledger, clips, progress, stop)
    complete = ledger.get_meta("complete_stages", [])
    try:
        for index, stage in enumerate(STAGES, 1):
            if args.only and stage != args.only:
                continue
            if stage in complete and not args.only:
                progress.stage_complete(index, len(STAGES), stage)
                if stage == args.until:
                    break
                continue
            missing_inputs = [s for s in STAGES[: index - 1] if s not in complete]
            if missing_inputs:
                print(f"Stage {stage} needs {', '.join(missing_inputs)} first.", file=sys.stderr)
                return 2
            STAGE_FUNCTIONS[stage](ctx)
            complete = sorted(set(complete) | {stage}, key=STAGES.index)
            ledger.set_meta("complete_stages", complete)
            progress.stage_complete(index, len(STAGES), stage)
            progress.log(f"{stage}: stage complete")
            if stage == args.until:
                break
    except (StopRequested, KeyboardInterrupt):
        progress.close()
        progress.log("stopped by the user")
        print("\nStopped. Run the same command again to continue where it stopped.")
        return EXIT_STOPPED
    except RuntimeError as error:
        # A stage that can't go on (too many failed units, a worker that can't start). The
        # work already done is kept.
        progress.close()
        progress.log(f"stopped by an error: {error}")
        print(f"\nStopped: {error}\nSee --status for the failed units. The finished work is "
              "kept: fix the cause and run the same command again.", file=sys.stderr)
        return EXIT_ERROR
    finally:
        stop.uninstall()
    progress.close()
    if len(complete) == len(STAGES):
        print(f"\nAll stages complete. Results are in {run_dir / 'analysis'}.")
    else:
        print(f"\nStopped after {complete[-1] if complete else 'no stage'}, as asked.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
