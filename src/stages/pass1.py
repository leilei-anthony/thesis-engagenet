"""Stage 1, first pass (Section 4.3): every second frame of every clip, once.

Unit: one clip. Output: ``pass1/<dataset>/<split>/<clip>.npz``. Outcomes: ``ok``,
``no_valid_frame``, ``missing_video``, ``timeout``, ``error``.
"""

from checkpoint import atomic_save_npz
from datasets import SPLITS, Clip
from stages.common import run_stage_units, safe_name

BACKEND_INIT = "feature_extraction:make_backend"


def unit(task, backend, report):  # noqa: ARG001
    clip = Clip(**task["clip"])
    if clip.video is None:
        return {"ok": True, "outputs": [], "info": {"status": "missing_video"}}
    out = backend.first_pass(clip)
    atomic_save_npz(task["out"], **out)
    n_valid = int(out["valid"].sum())
    return {"ok": True, "outputs": [task["rel"]], "info": {
        "status": "ok" if n_valid else "no_valid_frame",
        "n_frames": int(out["n_frames"]), "n_scanned": int(len(out["scanned_idx"])),
        "n_face": int(out["face"].sum()), "n_valid": n_valid, "seconds": float(out["seconds"]),
    }}


def run(ctx):
    tasks = {}
    for ds in ctx.datasets:
        for split in SPLITS:
            for clip in ctx.clips[ds][split]:
                rel = ctx.rel("pass1", ds, split, safe_name(clip.clip_id) + ".npz")
                tasks[f"{ds}/{split}/{clip.clip_id}"] = {
                    "clip": clip.as_dict(), "out": str(ctx.path(rel)), "rel": rel}
    run_stage_units(ctx, "pass1", "pass1 clips", tasks, "stages.pass1:unit",
                    init=BACKEND_INIT, init_args=(ctx.config, "pass1"),
                    timeout=ctx.config.get("clip_timeout_seconds"), unit="clips")
