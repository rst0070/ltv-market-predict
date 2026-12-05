"""FollowReference: past the frontier, C follows Market A's or B's published curve
for the same segment (scenario_futures B-4, B-5)."""

from typing import Literal

import numpy as np
import pandas as pd

from ltv.horizons import HORIZONS
from ltv.scenario.base import (
    PREV,
    Reason,
    ScenarioNotApplicable,
    SegmentFill,
    check_min_users,
    fill_with_growth,
    mean_at,
    require_frontier,
    segment_of,
)

MARKETS = ("A", "B")
SCALES = ("relative", "absolute")


class FollowReference(SegmentFill):
    """Up to F, C's same-user growth. Past F:

    - relative: growth(n) = M_F * (ref(n) - ref(prev(n))) / ref(F)
    - absolute: growth(n) = ref(n) - ref(prev(n))

    ref(n) is the reference vtd for (market, segment, n), whatever its value_type.
    The reference is copied at construction; it is never mutated.
    """

    name = "follow_reference"

    def __init__(
        self,
        reference: pd.DataFrame,
        market: Literal["A", "B"],
        min_users: int = 500,
        scale: Literal["relative", "absolute"] = "relative",
    ):
        if market not in MARKETS:
            raise ValueError(f"market must be one of {MARKETS}, got {market!r}")
        if scale not in SCALES:
            raise ValueError(f"scale must be one of {SCALES}, got {scale!r}")
        self.min_users = check_min_users(min_users)
        self.market, self.scale = market, scale
        rows = reference.loc[reference["market"] == market, ["segment", "horizon_days", "vtd"]]
        self._curves = {
            str(segment): {int(n): float(v) for n, v in zip(g["horizon_days"], g["vtd"])}
            for segment, g in rows.groupby("segment", sort=False)
        }
        self.name = f"follow_{market}(min_users={self.min_users}, scale={scale})"

    def fill(self, users: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
        segment = segment_of(users)
        f = require_frontier(users, self.min_users)
        ref = self._curve_from(segment, f)
        if self.scale == "relative":
            m_f = mean_at(users, f)
            if m_f <= 0 or ref[f] <= 0:
                raise ScenarioNotApplicable(segment, Reason.NONPOSITIVE_ANCHOR)
            factor = m_f / ref[f]
        else:
            factor = 1.0

        def growth_past(_users: pd.DataFrame, _f: int) -> dict[int, float]:
            return {n: factor * (ref[n] - ref[PREV[n]]) for n in HORIZONS if n > f}

        return fill_with_growth(users, self.min_users, growth_past)

    def _curve_from(self, segment: str, f: int) -> dict[int, float]:
        """ref(n) for every n >= F, or ScenarioNotApplicable(no_reference)."""
        curve = self._curves.get(segment, {})
        ref = {n: curve.get(n, float("nan")) for n in HORIZONS if n >= f}
        if any(np.isnan(v) for v in ref.values()):
            raise ScenarioNotApplicable(segment, Reason.NO_REFERENCE)
        return ref
