"""Whale groups (owner decision D5: whales are kept; the without-whale values are reported).

Moved out of notebook 03 so notebook 04 uses the same rule. A user's size is their peak
|VTD| over matured horizons. Two groups:

- gap: the users above the largest step of at least `gap_ratio`x among the top `gap_top`
  peaks (none when no step is that large);
- tail: the top `tail_share` of the segment's users by peak.

Groups are index labels of the cohort frame. Nothing here removes a user from a
recommendation; the groups only define the without-whale variants.
"""

import numpy as np
import pandas as pd

from ltv.horizons import HORIZONS, vtd_col

GAP_RATIO = 2.5
GAP_TOP = 20
TAIL_SHARE = 0.003


def peak_abs(frame: pd.DataFrame) -> pd.Series:
    """Each user's largest |VTD| over their matured horizons (immature cells are NA)."""
    return frame[[vtd_col(n) for n in HORIZONS]].abs().max(axis=1)


def largest_step(cohort: pd.DataFrame, segment: str, gap_top: int = GAP_TOP) -> float | None:
    """The largest ratio between consecutive peaks among the top `gap_top` (None if < 2 peaks)."""
    p = peak_abs(cohort[cohort["segment"] == segment]).dropna().sort_values(ascending=False)
    top = p[p > 0].head(gap_top + 1)  # a step down to a peak of 0 has no ratio
    ratios = [top.iloc[i] / top.iloc[i + 1] for i in range(len(top) - 1)]
    return max(ratios) if ratios else None


def whale_groups(
    cohort: pd.DataFrame,
    segment: str,
    gap_ratio: float = GAP_RATIO,
    gap_top: int = GAP_TOP,
    tail_share: float = TAIL_SHARE,
) -> dict[str, pd.Index]:
    """{"gap": ..., "tail": ...}: the segment's whale groups as cohort index labels."""
    p = peak_abs(cohort[cohort["segment"] == segment]).dropna().sort_values(ascending=False)
    top = p[p > 0].head(gap_top + 1)
    ratios = [top.iloc[i] / top.iloc[i + 1] for i in range(len(top) - 1)]
    gap = pd.Index([])
    if ratios and max(ratios) >= gap_ratio:
        gap = top.index[: int(np.argmax(ratios)) + 1]
    tail = p.index[: int(len(p) * tail_share)]
    return {"gap": gap, "tail": tail}


def whale_variants(cohort: pd.DataFrame, segment: str, top: int = 0, **rule) -> dict[str, pd.DataFrame]:
    """The cohort with all users, without the gap group, and without the tail group.

    With top > 0, also without the `top` users with the largest peak |VTD|, whether or
    not the rule flags them (a check, not a whale rule). Empty or repeated groups are
    skipped. Keys are "all users" and "without <group> (<count>)". Other segments are
    untouched.
    """
    out, seen = {"all users": cohort}, set()
    groups = whale_groups(cohort, segment, **rule)
    if top:
        peaks = peak_abs(cohort[cohort["segment"] == segment]).dropna().sort_values(ascending=False)
        groups[f"top {top} by peak"] = peaks.index[:top]
    for name, ids in groups.items():
        key = frozenset(ids)
        if len(ids) and key not in seen:
            seen.add(key)
            out[f"without {name} ({len(ids)})"] = cohort.drop(ids)
    return out
