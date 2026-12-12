"""Which clips go on to the next stage, from the outcomes recorded in the ledger.

These rules decide what later stages compute, so this module is part of the code lock
of every stage that uses it.
"""

from checkpoint import DONE
from stages.common import unit_infos


def clip_outcome(row):
    """A clip's outcome in one extraction stage, from its ledger row."""
    if row is None:
        return "not_run"
    if row["status"] == DONE:
        return (row["info"] or {}).get("status", "ok")
    message = row["message"] or ""
    if message == "timeout":
        return "timeout"
    if "HashMismatch" in message or "hash mismatch" in message:
        return "hash_mismatch"
    return "error"


def pass1_status(ctx, ds, split):
    infos = unit_infos(ctx.ledger, "pass1")
    return {clip.clip_id: infos.get(f"{ds}/{split}/{clip.clip_id}") for clip in ctx.clips[ds][split]}


def usable_after_pass1(ctx, ds, split):
    """Clips whose first pass found at least one valid frame."""
    status = pass1_status(ctx, ds, split)
    return [c for c in ctx.clips[ds][split] if clip_outcome(status[c.clip_id]) == "ok"]


def selected_clips(ctx, ds, split):
    """Clips for which every condition, in every version, kept at least one frame."""
    infos = unit_infos(ctx.ledger, "select")
    return [c for c in usable_after_pass1(ctx, ds, split)
            if clip_outcome(infos.get(f"{ds}/{split}/{c.clip_id}")) == "ok"]
