"""Reading back the CSV files the pipeline writes.

Clip and participant ids are always read as text. DAiSEE's ids are all digits
(``5000441001``), so a plain ``pd.read_csv`` would turn them into integers, and every
lookup by the id written in ``common_clips.txt`` or ``selections.json`` would fail.
"""

import pandas as pd

ID_COLUMNS = ("clip_id", "participant")


def read_table(path, **kwargs):
    """``pd.read_csv`` with the id columns kept as strings (when present)."""
    dtype = dict(kwargs.pop("dtype", None) or {})
    with open(path, encoding="utf-8") as f:
        header = f.readline().rstrip("\r\n").split(",")
    for column in ID_COLUMNS:
        if column in header:
            dtype.setdefault(column, str)
    return pd.read_csv(path, dtype=dtype or None, **kwargs)
