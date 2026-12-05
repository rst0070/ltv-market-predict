"""CPace: past the frontier, C keeps its own recent pace (scenario_futures B-3)."""

import numpy as np
import pandas as pd

from ltv.horizons import HORIZONS, vtd_col
from ltv.scenario.base import PREV, SegmentFill, check_min_users, fill_with_growth, vtd_at

WINDOW_DAYS = 90


class CPace(SegmentFill):
    """Up to F, C's same-user growth. Past F, growth(n) = pace * (n - prev(n)), where
    pace is the same-user mean of (vtd_F - vtd_G) / (F - G) and G is the last horizon
    at or before F - 90 (day 0 when none is). A negative pace is kept."""

    name = "c_pace"

    def __init__(self, min_users: int = 500):
        self.min_users = check_min_users(min_users)
        self.name = f"c_pace(min_users={self.min_users})"

    def fill(self, users: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
        return fill_with_growth(users, self.min_users, _pace_growth)


def window_start(f: int) -> int:
    """G = max({0} ∪ {h in HORIZONS : h <= F - 90})."""
    return max([0, *(h for h in HORIZONS if h <= f - WINDOW_DAYS)])


def pace(users: pd.DataFrame, f: int) -> float:
    """Same-user mean of (vtd_F - vtd_G) / (F - G), over users with a non-NA vtd_F."""
    g = window_start(f)
    per_user = (vtd_at(users, f) - vtd_at(users, g)) / (f - g)
    return float(per_user[users[vtd_col(f)].notna()].mean())


def _pace_growth(users: pd.DataFrame, f: int) -> dict[int, float]:
    p = pace(users, f)
    return {n: p * (n - PREV[n]) for n in HORIZONS if n > f}
