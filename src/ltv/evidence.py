"""What a strategy may see: one segment's observed points, and other markets' curves.

Points are the one form in which both Market C (user level) and Markets A/B
(aggregated curves) can reach the same strategy. Turning users into points has one
correct answer, so it lives here; any support threshold belongs to the strategy.
"""

import math
from dataclasses import dataclass
from numbers import Real

import pandas as pd

from ltv.horizons import HORIZONS, vtd_col


class PointsError(ValueError):
    """Counts or means that are not a valid Points."""


@dataclass(frozen=True)
class Points:
    """Matured-user count and mean VTD at each horizon, aligned with HORIZONS.

    A count is an int >= 0. mean is None exactly when the count is 0.
    """

    ftd_count: tuple[int, ...]
    mean: tuple[float | None, ...]

    def __post_init__(self):
        counts, means = tuple(self.ftd_count), tuple(self.mean)
        if len(counts) != len(HORIZONS) or len(means) != len(HORIZONS):
            raise PointsError(f"expected {len(HORIZONS)} counts and means, got {len(counts)} and {len(means)}")
        for n, count, mean in zip(HORIZONS, counts, means):
            if isinstance(count, bool) or not isinstance(count, int) or count < 0:
                raise PointsError(f"at horizon {n}, count {count!r} is not an int >= 0")
            if (mean is None) != (count == 0):
                raise PointsError(f"at horizon {n}, mean must be None exactly when count is 0 (count={count}, mean={mean!r})")
            if mean is not None and (isinstance(mean, bool) or not isinstance(mean, Real) or not math.isfinite(mean)):
                raise PointsError(f"at horizon {n}, mean {mean!r} is not a finite real number")
        object.__setattr__(self, "ftd_count", counts)
        object.__setattr__(self, "mean", tuple(None if m is None else float(m) for m in means))


@dataclass(frozen=True, eq=False)
class Evidence:
    """One segment to estimate: its own points, and the reference curves of other markets.

    reference holds no part of the curve being estimated (in an A/B mask fixture the
    target curve's rows are removed).
    """

    segment: str
    target: Points
    reference: pd.DataFrame


def cohort_points(cohort: pd.DataFrame, segment: str) -> Points:
    """Count and mean of the segment's non-NA vtd_dN cells, per horizon (a Cohort input)."""
    users = cohort.loc[cohort["segment"] == segment]
    counts, means = [], []
    for n in HORIZONS:
        matured = users[vtd_col(n)].dropna()
        counts.append(len(matured))
        means.append(float(matured.mean()) if len(matured) else None)
    return Points(tuple(counts), tuple(means))


def c_evidence(cohort: pd.DataFrame, reference: pd.DataFrame, segment: str) -> Evidence:
    """Evidence for one Market C segment: its points from the cohort, and the whole reference."""
    return Evidence(segment, cohort_points(cohort, segment), reference)
