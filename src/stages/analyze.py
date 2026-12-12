"""Stage 8, analysis (Section 4.6): the comparisons, tables and figures of Chapter 5.

Units, run in the main process: one per dataset, then, when both datasets are in the
run, one for generalization across them. Outputs under ``analysis/<dataset>/`` and
``analysis/generalization/``.
"""

from stages.common import STAGES, run_stage_units


def unit(task, state, report):  # noqa: ARG001
    from analysis import analyze_dataset, generalize

    if task["kind"] == "dataset":
        summary = analyze_dataset(task["predictions"], task["features"], task["dataset"], task["out"],
                                  allow_incomplete=task["allow_incomplete"], report=report)
        return {"ok": True, "outputs": [task["rel"] + "/summary.json"], "info": summary}
    generalize(task["analysis"], task["datasets"], task["out"])
    return {"ok": True, "outputs": [task["rel"] + "/generalization_selection.csv"], "info": {}}


def run(ctx):
    allow = bool(ctx.config.get("analysis", {}).get("allow_incomplete", False))
    tasks = {}
    for ds in ctx.datasets:
        rel = ctx.rel("analysis", ds)
        tasks[f"{ds}"] = {"kind": "dataset", "dataset": ds, "allow_incomplete": allow,
                          "predictions": str(ctx.path("study/predictions")),
                          "features": str(ctx.path("features")), "out": str(ctx.path(rel)), "rel": rel}
    failed = run_stage_units(ctx, "analyze", "analysis", tasks, "stages.analyze:unit", workers=0,
                             unit="datasets")
    if failed:
        raise RuntimeError("analysis failed. See --status for the message, then rerun with "
                           "--retry_failed analyze")
    if len(ctx.datasets) == 2:
        rel = ctx.rel("analysis", "generalization")
        failed = run_stage_units(ctx, "analyze.generalization", "generalization", {"both": {
            "kind": "generalization", "analysis": str(ctx.path("analysis")),
            "datasets": ctx.datasets, "out": str(ctx.path(rel)), "rel": rel}},
            "stages.analyze:unit", workers=0, unit="steps", index=STAGES.index("analyze") + 1)
        if failed:
            raise RuntimeError("the generalization analysis failed. See --status for the message, "
                               "then rerun with --retry_failed analyze")
