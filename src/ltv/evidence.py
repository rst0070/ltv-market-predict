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


def _finite_real(x) -> bool:
    return not isinstance(x, bool) and isinstance(x, Real) and math.isfinite(x)


@dataclass(frozen=True)
class Points:
    """Matured-user count and mean VTD at each horizon, aligned with HORIZONS.

    A count is an int >= 0. mean is None exactly when the count is 0.

    prior_mean[b] is the mean VTD at the horizon before b over the same users as
    mean[b], so mean[b] against prior_mean[b] is growth on one fixed set of users
    (docs/specs/same_user_factors.md). It is None at the first horizon and where
    the count is 0, and may be None elsewhere when the source cannot provide it.
    """

    ftd_count: tuple[int, ...]
    mean: tuple[float | None, ...]
    prior_mean: tuple[float | None, ...] = (None,) * len(HORIZONS)

    def __post_init__(self):
        counts, means, priors = tuple(self.ftd_count), tuple(self.mean), tuple(self.prior_mean)
        if len(counts) != len(HORIZONS) or len(means) != len(HORIZONS):
            raise PointsError(f"expected {len(HORIZONS)} counts and means, got {len(counts)} and {len(means)}")
        if len(priors) != len(HORIZONS):
            raise PointsError(f"expected {len(HORIZONS)} prior means, got {len(priors)}")
        for i, (n, count, mean, prior) in enumerate(zip(HORIZONS, counts, means, priors)):
            if isinstance(count, bool) or not isinstance(count, int) or count < 0:
                raise PointsError(f"at horizon {n}, count {count!r} is not an int >= 0")
            if (mean is None) != (count == 0):
                raise PointsError(f"at horizon {n}, mean must be None exactly when count is 0 (count={count}, mean={mean!r})")
            if mean is not None and not _finite_real(mean):
                raise PointsError(f"at horizon {n}, mean {mean!r} is not a finite real number")
            if prior is not None and (i == 0 or count == 0):
                raise PointsError(f"at horizon {n}, prior_mean must be None (count={count}, prior_mean={prior!r})")
            if prior is not None and not _finite_real(prior):
                raise PointsError(f"at horizon {n}, prior_mean {prior!r} is not a finite real number")
        object.__setattr__(self, "ftd_count", counts)
        object.__setattr__(self, "mean", tuple(None if m is None else float(m) for m in means))
        object.__setattr__(self, "prior_mean", tuple(None if p is None else float(p) for p in priors))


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
    """Count and mean of the segment's non-NA vtd_dN cells, per horizon (a Cohort input).

    prior_mean at horizon b is the mean of the previous horizon's VTD over the same
    users matured to b. Maturity is monotone in a Cohort, so each of them has it.
    """
    users = cohort.loc[cohort["segment"] == segment]
    counts, means, priors = [], [], []
    for i, n in enumerate(HORIZONS):
        matured = users[vtd_col(n)].dropna()
        counts.append(len(matured))
        means.append(float(matured.mean()) if len(matured) else None)
        if i == 0 or not len(matured):
            priors.append(None)
        else:
            priors.append(float(users.loc[matured.index, vtd_col(HORIZONS[i - 1])].mean()))
    return Points(tuple(counts), tuple(means), tuple(priors))


def c_evidence(cohort: pd.DataFrame, reference: pd.DataFrame, segment: str) -> Evidence:
    """Evidence for one Market C segment: its points from the cohort, and the whole reference."""
    return Evidence(segment, cohort_points(cohort, segment), reference)
