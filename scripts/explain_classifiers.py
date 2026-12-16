"""What the classifiers use (Section 4.6.11), from the saved data of a finished main run.

    python scripts/explain_classifiers.py --config configs/study.yaml                # everything (resumes)
    python scripts/explain_classifiers.py --config configs/study.yaml --only best    # one phase
    python scripts/explain_classifiers.py --config configs/study.yaml --status

Phases, in order:
    best    the best configuration of each dataset
    mean    feature groups (MediaPipe arm) and face regions (learned arm), mean of the frames
    concat  frame positions, both arms; the slowest, since it retrains the largest classifiers

Each classifier is trained again and must reproduce the main run's saved predictions
(``src/explain.py``). Results go to ``<run_dir>/explain/``, with its own ledger; the main
run's files are only read. The tables are rewritten after every phase:
``best_configuration.csv``, ``feature_groups.csv``, ``face_regions.csv`` and
``frame_positions.csv``, each of the last three also ``_by_rule`` (mean over the three
classifiers).

Ctrl+C once lets the running units finish, twice stops at once. The same command
continues. Exit codes: 0 done, 1 some units failed, 2 refused, 3 stopped by the user.
"""

import argparse
import json
import sqlite3
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

import yaml  # noqa: E402

import explain  # noqa: E402
from checkpoint import (  # noqa: E402
    DONE, FAILED, Ledger, code_state, config_sha256, library_versions, remove_temp_files,
)
from codelock import changed_files, stage_lock  # noqa: E402
from combine import COMBINATIONS  # noqa: E402
from dataset import ARMS  # noqa: E402
from datasets import resolve_path  # noqa: E402
from runlock import RunLock, RunLocked  # noqa: E402
from runner import Progress, StopFlag, StopRequested, run_units  # noqa: E402
from selection import CONDITIONS, VERSIONS  # noqa: E402
from training import CLASSIFIERS  # noqa: E402

EXIT_FAILED, EXIT_REFUSED, EXIT_STOPPED = 1, 2, 3


class Refused(RuntimeError):
    pass


def read_main_run(run_dir, config):
    """The manifest of the finished main run, read without writing to its ledger."""
    path = Path(run_dir) / "state.sqlite"
    if not path.exists():
        raise Refused(f"there is no run in {run_dir}.")
    db = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True, timeout=30)
    try:
        meta = {name: json.loads(value) for name, value in db.execute("SELECT name, value FROM meta")}
    finally:
        db.close()
    if "analyze" not in meta.get("complete_stages", []):
        raise Refused("the main run isn't finished: its best configurations come from the analyze stage.")
    if meta["manifest"]["config_sha256"] != config_sha256(config):
        raise Refused("this config isn't the one the main run used.")
    return meta["manifest"]


def build_settings(config, manifest, allow_dirty):
    """What the results depend on. Refuses a start that couldn't reproduce the main run."""
    code = code_state(REPO_ROOT)
    if code["dirty"] and not allow_dirty:
        raise Refused("the code has uncommitted edits. Commit them first, so the results can be traced "
                      "to one commit:\n  " + "\n  ".join(code["dirty_files"][:20]))
    libraries = library_versions()
    changed = [f"{name} {version} -> {libraries.get(name)}"
               for name, version in manifest["libraries"].items() if libraries.get(name) != version]
    if changed:
        raise Refused("libraries changed since the main run: " + ", ".join(changed))
    return {"files": stage_lock("explain"), "repeats": explain.REPEATS, "seed": explain.SHUFFLE_SEED,
            "main_commit": manifest["code"]["commit"], "commit": code["commit"]}


def check_settings(ledger, settings):
    old = ledger.get_meta("settings")
    if old is None:
        ledger.set_meta("settings", settings)
        return
    changed = changed_files(old["files"], settings["files"])
    changed += [k for k in ("repeats", "seed", "main_commit") if old[k] != settings[k]]
    if changed:
        raise Refused("these changed since the analysis started: " + ", ".join(changed) + ". Restore them, "
                      "or delete the explain folder to start it again.")


def make_tasks(config, run_dir, out_dir):
    study = config.get("study", {})

    def grid(name, default):
        value = study.get(name)
        return list(default) if value in (None, "all") else list(value)

    datasets = list(config["datasets"])
    design = {"arms": grid("arms", ARMS), "conditions": grid("conditions", [c.id for c in CONDITIONS]),
              "combinations": grid("combinations", COMBINATIONS),
              "classifiers": grid("classifiers", CLASSIFIERS), "versions": grid("versions", VERSIONS)}
    best = {ds: json.loads((run_dir / "analysis" / ds / "summary.json").read_text())["best_configuration"]
            for ds in datasets}
    return explain.build_tasks(run_dir, out_dir, datasets, design, best,
                               int(config.get("threads_per_worker", 1)))


def print_status(out_dir, tasks):
    ledger = Ledger(out_dir / "state.sqlite")
    try:
        for phase in explain.PHASES:
            counts = ledger.counts(f"explain.{phase}")
            print(f"{phase}: {counts[DONE]}/{len(tasks[phase])} done, {counts[FAILED]} failed")
            for row in ledger.infos(f"explain.{phase}"):
                if row["status"] == FAILED:
                    print(f"  {row['key']}: {(row['message'] or '').strip().splitlines()[-1]}")
    finally:
        ledger.close()


def run(args, config, tasks, settings, out_dir):
    ledger = Ledger(out_dir / "state.sqlite")
    stop = progress = None
    try:
        check_settings(ledger, settings)
        remove_temp_files(out_dir)
        ledger.reset_interrupted()
        ledger.verify_outputs(out_dir)
        phases = [args.only] if args.only else [p for p in explain.PHASES if tasks[p]]
        threads = int(config.get("threads_per_worker", 1))
        workers = args.workers if args.workers is not None else int(config.get("train_workers", 1))
        stop = StopFlag().install()
        progress = Progress(out_dir / "progress.log", len(phases), enabled=not args.no_progress)
        failed = 0
        for index, phase in enumerate(phases, 1):
            stage = f"explain.{phase}"
            ledger.add(stage, list(tasks[phase]))
            if args.retry_failed:
                ledger.reset_failed(stage)
            counts = ledger.counts(stage)
            progress.begin_stage(index, len(phases), stage, explain.PHASE_LABELS[phase], counts["total"],
                                 counts[DONE], counts[FAILED], "units")
            try:
                failed += run_units(stage, tasks[phase], "explain:unit", ledger, progress, stop,
                                    workers=workers, init_path="workers:init_torch",
                                    init_args=(threads,), threads=threads)
            finally:
                progress.end_stage()
                explain.write_tables(out_dir)
            progress.stage_complete(index, len(phases), stage)
    except (StopRequested, KeyboardInterrupt):
        print("\nStopped. Run the same command again to continue where it stopped.")
        return EXIT_STOPPED
    finally:
        if stop is not None:
            stop.uninstall()
        if progress is not None:
            progress.close()
        ledger.close()
    if failed:
        print(f"\n{failed} units failed. See --status, then run again with --retry_failed.", file=sys.stderr)
        return EXIT_FAILED
    print(f"\nDone. The tables are in {out_dir}.")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--config", required=True, help="the config of the finished run")
    parser.add_argument("--only", choices=explain.PHASES, help="run one phase")
    parser.add_argument("--workers", type=int, help="worker processes (default: train_workers of the config)")
    parser.add_argument("--status", action="store_true", help="show what is done and exit")
    parser.add_argument("--retry_failed", action="store_true", help="try failed units again")
    parser.add_argument("--allow_dirty", action="store_true",
                        help="allow uncommitted code (only with test_run: true in the config)")
    parser.add_argument("--no_progress", action="store_true", help="no progress bars")
    args = parser.parse_args(argv)
    config = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    config.setdefault("backend", "mediapipe")
    run_dir = resolve_path(config["run_dir"], REPO_ROOT)
    out_dir = run_dir / "explain"
    try:
        if args.allow_dirty and not config.get("test_run"):
            raise Refused("--allow_dirty is only for test configs (test_run: true).")
        manifest = read_main_run(run_dir, config)
        tasks = make_tasks(config, run_dir, out_dir)
        if args.only and not tasks[args.only]:
            raise Refused(f"the main run has no configurations for the phase {args.only}.")
        if args.status:
            if not (out_dir / "state.sqlite").exists():
                print("Not started.")
                return 0
            print_status(out_dir, tasks)
            return 0
        settings = build_settings(config, manifest, args.allow_dirty)
        out_dir.mkdir(parents=True, exist_ok=True)
        try:
            lock = RunLock(out_dir).acquire()
        except RunLocked:
            raise Refused("this analysis is already running in another window.") from None
        try:
            return run(args, config, tasks, settings, out_dir)
        finally:
            lock.release()
    except Refused as error:
        print(f"Can't start: {error}", file=sys.stderr)
        return EXIT_REFUSED


if __name__ == "__main__":
    sys.exit(main())
