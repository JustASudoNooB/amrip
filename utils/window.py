"""
Window and coverage utilities.

The Data Integrity Charter forbids silent backfilling. These helpers make
the effective common window EXPLICIT and report per-series coverage so the
manifest can state exactly how much usable history each module really has.
"""
from __future__ import annotations
import pandas as pd


def coverage(series: pd.Series) -> dict:
    """Return first/last valid date and non-null observation count."""
    s = series.dropna()
    if s.empty:
        return dict(start=None, end=None, n_obs=0)
    return dict(
        start=str(s.index.min().date()),
        end=str(s.index.max().date()),
        n_obs=int(s.shape[0]),
    )


def common_window(frame: pd.DataFrame) -> tuple[pd.Timestamp | None, pd.Timestamp | None]:
    """
    The intersection window across all columns: the latest start and the
    earliest end among non-empty columns. This is the only window in which
    EVERY selected series exists simultaneously.
    """
    starts, ends = [], []
    for col in frame.columns:
        s = frame[col].dropna()
        if s.empty:
            continue
        starts.append(s.index.min())
        ends.append(s.index.max())
    if not starts:
        return None, None
    return max(starts), min(ends)


def align_to_common(frame: pd.DataFrame) -> pd.DataFrame:
    """Clip a frame to its common window. Does NOT fill missing history."""
    lo, hi = common_window(frame)
    if lo is None:
        return frame
    return frame.loc[lo:hi]
