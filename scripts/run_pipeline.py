"""Runs the whole study with one command, and continues where it stopped.

    python scripts/run_pipeline.py --config configs/study.yaml

Stages, for both datasets, in order:

    pass1 -> cues -> selectors -> select -> pass2 -> assemble -> train (3,840 runs) -> analyze

Stop it at any time: Ctrl+C (once: finish the running units; twice: stop now), closing
the terminal, shutting down, or a power cut. Run the same command again to continue.
Only the units that were running when it stopped are redone, and the results are the
same as those of a run that never stopped.

Watch and pause it from a browser with ``python scripts/monitor.py --config ...``, or
from a second terminal:
    --control pause     no new unit starts; running units finish (Pause)
    --control freeze    also suspend the workers at once (Pause now)
    --control resume    carry on
    --control stop      as one Ctrl+C

Other uses:
    --status              what is done, what failed, and the time left, without running
    --until pass2         stop after a stage (for example, finish extraction first)
    --dry_run             print the design (conditions, runs, comparisons) and the clip
                          counts, without running anything
    --retry_failed pass2  run a stage's failed units again (and redo every later stage
                          that has started)
    --redo analyze        run a stage again from the start, with every later stage

The run is locked to the config, libraries and data it started with, and each stage to
the code it started with (src/codelock.py). If any of them changed, it refuses to continue
and says what changed. Only run_dir, workers and train_workers may change between
sessions, since they don't affect the results.

A real run needs committed code and a video for every labeled clip (or
--allow_missing_videos). --allow_dirty is for configs with test_run: true.

Only one run at a time can work in a run folder (src/runlock.py): a second start while
one is going is refused. --status and --control work while a run is going.

Exit codes: 0 done (or stopped after --until), 1 a stage couldn't go on (see --status),
2 the run can't continue (changed inputs, a missing earlier stage, a refused start,
another run going in the same folder), 3 stopped by the user.
"""

import argparse
import json
import shutil
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

import pandas as pd  # noqa: E402
import yaml  # noqa: E402

from checkpoint import (  # noqa: E402
    DONE, FAILED, Ledger, ManifestMismatch, atomic_write_csv, atomic_write_json,
    build_manifest, check_or_record_manifest, remove_temp_files,
)
from codelock import CodeChanged, check_locks, stage_lock  # noqa: E402
from control import Control, write_control  # noqa: E402
from datasets import SPLITS, all_clips, check_participants_disjoint, fingerprint, resolve_path  # noqa: E402
from live import LIVE_FILE, LiveWriter  # noqa: E402
from runlock import RunLock, RunLocked  # noqa: E402
from runner import Progress, StopFlag, StopRequested  # noqa: E402
from stages import (  # noqa: E402
    LEDGER_STAGES, STAGE_DIRS, STAGE_MODULES, STAGES, Context, stage_function, training_design,
)

EXIT_ERROR = 1
EXIT_REFUSED = 2
EXIT_STOPPED = 3
CONTROL_STATES = {"pause": "pause", "freeze": "freeze", "resume": "run", "stop": "stop"}


def load_config(path):
    """The config as written. Paths in it stay relative to the repository, so moving the
    repository doesn't change the config's hash."""
    config = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    config.setdefault("backend", "mediapipe")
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


def data_fingerprint(config, clips, model_hashes):
    out = {name: fingerprint(name, cfg, REPO_ROOT, clips[name])
           for name, cfg in config["datasets"].items()}
    out.update({f"model:{name}": digest for name, digest in model_hashes.items()})
    return out


def missing_videos(clips):
    return {f"{name} {split}": sum(1 for c in clips[name][split] if c.video is None)
            for name in clips for split in SPLITS}


def print_status(ledger, run_dir):
    manifest = ledger.get_meta("manifest")
    if manifest is None:
        print("This run has not started yet.")
        return
    started = ledger.get_meta("started")
    sessions = ledger.get_meta("sessions", [])
    commit = (sessions[-1]["commit"] if sessions else manifest["code"].get("commit")) or "unknown"
    print(f"Run started {time.strftime('%Y-%m-%d %H:%M', time.localtime(started))}, "
          f"{len(sessions)} sessions, last at commit {commit[:10]}")
    live = Path(run_dir) / LIVE_FILE
    if live.exists():
        try:
            data = json.loads(live.read_text(encoding="utf-8"))
            age = time.time() - data["heartbeat"]
            state = data["state"] if age < 5 else f"not running (last: {data['state']})"
            print(f"Now: {state}")
        except (OSError, ValueError, KeyError):
            pass
    complete = set(ledger.get_meta("complete_stages", []))
    locks = ledger.get_meta("code_locks", {})
    for i, stage in enumerate(STAGES, 1):
        mark = "complete" if stage in complete else ""
        print(f"\n{i}. {stage} {mark}")
        if stage in locks:
            print(f"   code locked {time.strftime('%Y-%m-%d %H:%M', time.localtime(locks[stage]['recorded']))}"
                  f" at commit {(locks[stage].get('commit') or 'unknown')[:10]}, "
                  f"{len(locks[stage]['files'])} files")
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


# --------------------------------------------------------------------------------------
# Redoing work: --retry_failed and --redo
# --------------------------------------------------------------------------------------

def started_stages(ledger):
    complete = set(ledger.get_meta("complete_stages", []))
    locks = ledger.get_meta("code_locks", {})
    return [s for s in STAGES if s in complete or s in locks
            or any(ledger.counts(name)["total"] for name in LEDGER_STAGES[s])]


def reset_plan(ledger, retry=None, redo=None):
    """What --retry_failed or --redo would change: {"retry": stage or None, "failed":
    {ledger stage: count}, "redo": [stages run again from the start]}."""
    if not retry and not redo:
        return None
    first = retry or redo
    started = started_stages(ledger)
    later = [s for s in STAGES[STAGES.index(first) + 1:] if s in started]
    plan = {"retry": retry, "failed": {}, "redo": later}
    if retry:
        plan["failed"] = {name: ledger.counts(name)[FAILED] for name in LEDGER_STAGES[retry]}
    else:
        plan["redo"] = ([redo] if redo in started else []) + later
    return plan


def describe_plan(plan, ledger):
    lines = []
    for name, n in plan["failed"].items():
        if n:
            lines.append(f"{name}: {n} failed units will run again")
    for stage in plan["redo"]:
        n = sum(ledger.counts(name)["total"] for name in LEDGER_STAGES[stage])
        lines.append(f"{stage}: all {n} units will run again from the start; its outputs "
                     f"({', '.join(STAGE_DIRS[stage])}/) are moved to superseded/")
    return lines


def apply_plan(plan, ledger, run_dir, progress_log):
    stamp = time.strftime("%Y%m%d-%H%M%S")
    complete = ledger.get_meta("complete_stages", [])
    locks = ledger.get_meta("code_locks", {})
    if plan["retry"]:
        for name in LEDGER_STAGES[plan["retry"]]:
            ledger.reset_failed(name)
        complete = [s for s in complete if s != plan["retry"]]
    for stage in plan["redo"]:
        for name in LEDGER_STAGES[stage]:
            ledger.delete_stage(name)
        for folder in STAGE_DIRS[stage]:
            source = Path(run_dir) / folder
            if source.exists():
                target = Path(run_dir) / "superseded" / stamp / folder
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(source), str(target))
        complete = [s for s in complete if s != stage]
        locks.pop(stage, None)
    ledger.set_meta("complete_stages", complete)
    ledger.set_meta("code_locks", locks)
    history = ledger.get_meta("resets", [])
    history.append({"time": time.time(), **plan})
    ledger.set_meta("resets", history)
    with open(progress_log, "a", encoding="utf-8") as f:
        f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} reset: {json.dumps(plan)}\n")


def confirm(lines, assume_yes):
    print("This will change the run:\n  " + "\n  ".join(lines))
    if assume_yes:
        return True
    no_terminal = "Add --yes to confirm when not running in a terminal."
    if not sys.stdin.isatty():
        print(no_terminal, file=sys.stderr)
        return False
    try:
        return input("Continue? [y/N] ").strip().lower() in ("y", "yes")
    except EOFError:     # Windows reports the null device (NUL) as a terminal
        print("\n" + no_terminal, file=sys.stderr)
        return False


# --------------------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------------------

def refuse(message):
    print(f"Can't start: {message}", file=sys.stderr)
    return EXIT_REFUSED


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--config", required=True, help="for example configs/study.yaml")
    parser.add_argument("--status", action="store_true")
    parser.add_argument("--dry_run", action="store_true")
    parser.add_argument("--until", choices=STAGES)
    parser.add_argument("--only", choices=STAGES, help="run one stage (its inputs must be complete)")
    parser.add_argument("--retry_failed", choices=STAGES, metavar="STAGE",
                        help="run the failed units of a stage again, and redo the later stages")
    parser.add_argument("--redo", choices=STAGES, metavar="STAGE",
                        help="run a stage again from the start, with every later stage")
    parser.add_argument("--yes", action="store_true", help="don't ask before --retry_failed or --redo")
    parser.add_argument("--control", choices=sorted(CONTROL_STATES),
                        help="pause, freeze, resume or stop a run that is running, then exit")
    parser.add_argument("--allow_dirty", action="store_true",
                        help="allow uncommitted code edits (only with test_run: true in the config)")
    parser.add_argument("--allow_missing_videos", action="store_true",
                        help="start although some labeled clips have no video (they are excluded)")
    parser.add_argument("--no_progress", action="store_true", help="no progress bars (logs still written)")
    args = parser.parse_args(argv)
    if args.retry_failed and args.redo:
        parser.error("use --retry_failed or --redo, not both")

    config = load_config(args.config)
    run_dir = resolve_path(config["run_dir"], REPO_ROOT)

    if args.control:
        write_control(run_dir, CONTROL_STATES[args.control], "command line")
        print(f"Asked the run in {run_dir} to {args.control}.")
        return 0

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

    if args.allow_dirty and not config.get("test_run"):
        return refuse("--allow_dirty is only for test configs (test_run: true). Commit the "
                      "code, so the run can be traced to one commit.")

    run_dir.mkdir(parents=True, exist_ok=True)
    if args.status:
        print_status(Ledger(run_dir / "state.sqlite"), run_dir)
        return 0

    # One run at a time per run folder: taken before the ledger is opened, held to the end.
    lock = RunLock(run_dir)
    try:
        lock.acquire()
    except RunLocked as error:
        return refuse(str(error))
    try:
        return run_session(args, config, run_dir)
    finally:
        lock.release()


def run_session(args, config, run_dir):
    """One session of the run, under the run lock: the remaining checks, then the stages."""
    ledger = Ledger(run_dir / "state.sqlite")
    model_hashes = {}
    if config["backend"] == "mediapipe":
        from feature_extraction import ensure_models

        model_hashes = ensure_models(config)
    clips = list_all_clips(config)
    new_run = ledger.get_meta("manifest") is None
    if new_run:
        missing = {k: n for k, n in missing_videos(clips).items() if n}
        if missing and not args.allow_missing_videos:
            return refuse("some labeled clips have no video: "
                          + ", ".join(f"{k}: {n}" for k, n in missing.items())
                          + ". Finish the download, or add --allow_missing_videos to exclude them.")
    manifest = build_manifest(config, REPO_ROOT, data_fingerprint(config, clips, model_hashes),
                              config_path=args.config)
    try:
        resumed = check_or_record_manifest(ledger, manifest, allow_dirty=args.allow_dirty)
    except ManifestMismatch as error:
        print(f"Can't continue: {error}", file=sys.stderr)
        return EXIT_REFUSED

    # Redo work if asked, then check that every started stage still has its code.
    plan = reset_plan(ledger, args.retry_failed, args.redo) if resumed else None
    locks = {stage: stage_lock(STAGE_MODULES[stage]) for stage in STAGES}
    recorded = ledger.get_meta("code_locks", {})
    kept = {s: lock for s, lock in recorded.items() if not plan or s not in plan["redo"]}
    try:
        check_locks(kept, locks)
    except CodeChanged as error:
        print(f"Can't continue: {error}", file=sys.stderr)
        return EXIT_REFUSED
    if plan:
        lines = describe_plan(plan, ledger)
        if lines:
            if not confirm(lines, args.yes):
                print("Nothing changed.")
                return EXIT_REFUSED
            apply_plan(plan, ledger, run_dir, run_dir / "progress.log")
            recorded = ledger.get_meta("code_locks", {})

    removed = remove_temp_files(run_dir)
    reset = ledger.reset_interrupted()
    missing_outputs = ledger.verify_outputs(run_dir)
    if resumed:
        print(f"Continuing the run in {run_dir}: {reset} interrupted units will be redone"
              + (f", {missing_outputs} with missing outputs" if missing_outputs else "")
              + (f", {removed} partial files removed" if removed else "") + ".")
    else:
        print(f"Starting a new run in {run_dir}.")
        atomic_write_json(run_dir / "design.json", design_summary(config))
        for name in clips:
            for split in SPLITS:
                atomic_write_csv(run_dir / "clips" / f"{name}_{split}.csv",
                                 pd.DataFrame([c.as_dict() for c in clips[name][split]]))

    control = Control(run_dir)
    control.reset()
    stop = StopFlag().install()
    progress = Progress(run_dir / "progress.log", len(STAGES), enabled=not args.no_progress)
    live = LiveWriter(run_dir, progress, info={"config": str(Path(args.config).resolve()),
                                               "stages": list(STAGES)}).start()
    ctx = Context(config, REPO_ROOT, run_dir, ledger, clips, progress, stop, control)
    complete = ledger.get_meta("complete_stages", [])
    ended = "error"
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
                ended = "refused"
                return EXIT_REFUSED
            if stage not in recorded:
                recorded[stage] = {"files": locks[stage], "recorded": time.time(),
                                   "commit": manifest["code"]["commit"], "dirty": manifest["code"]["dirty"]}
                ledger.set_meta("code_locks", recorded)
            stage_function(stage)(ctx)
            complete = sorted(set(complete) | {stage}, key=STAGES.index)
            ledger.set_meta("complete_stages", complete)
            progress.stage_complete(index, len(STAGES), stage)
            progress.log(f"{stage}: stage complete")
            if stage == args.until:
                break
        ended = ("finished" if len(complete) == len(STAGES)
                 else "stopped after " + (complete[-1] if complete else "no stage"))
    except (StopRequested, KeyboardInterrupt):
        ended = "stopped"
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
        live.stop(ended)
    progress.close()
    if len(complete) == len(STAGES):
        print(f"\nAll stages complete. Results are in {run_dir / 'analysis'}.")
    else:
        print(f"\nStopped after {complete[-1] if complete else 'no stage'}, as asked.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
