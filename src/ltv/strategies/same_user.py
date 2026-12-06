"""SameUser: the D6 re-score candidate. Another strategy, run on same-user chained points.

Owner decision D6 (docs/decisions.md, docs/specs/same_user_factors.md). In C, each
horizon's open mean is taken over a different set of users, so its steps mix real
growth with users entering and leaving. This wrapper replaces the reliable means
(>= min_ftd users) with a chain of same-user steps and hands the result to `inner`:

    chained[first] = mean[first]
    chained[b]     = chained[a] + (mean[b] - prior_mean[b])     a = the horizon before b

The step is a difference, not a ratio, so it stays defined when values are near or
below 0 (borealis, cobalt). The chain stops at the first reliable horizon without a
prior mean; A/B points have none, so on the A/B mask this is exactly `inner`.

Shared, not segment-specific: it is the same rule for every segment it wraps.
"""

from dataclasses import replace

from ltv.evidence import Evidence, Points
from ltv.strategies.baseline import _positive_int
from ltv.strategy import Curve, HorizonEstimate, Strategy

NOTE = "points are the same-user chain (D6)"


def chained_points(points: Points, min_ftd: int) -> Points:
    """`points` with each reliable mean replaced by the same-user chain. Returns the
    same object when nothing is chained (no reliable second horizon with a prior)."""
    means = list(points.mean)
    if not points.ftd_count or points.ftd_count[0] < min_ftd:
        return points
    changed = False
    for i in range(1, len(means)):
        prior = points.prior_mean[i]
        if points.ftd_count[i] < min_ftd or prior is None:
            break
        means[i] = means[i - 1] + (points.mean[i] - prior)
        changed = True
    return replace(points, mean=tuple(means)) if changed else points


class SameUser(Strategy):
    name = "same_user"

    def __init__(self, inner: Strategy, min_ftd: int = 500):
        self.inner = inner
        self.min_ftd = _positive_int("min_ftd", min_ftd)
        self.name = f"same_user+{inner.name}"

    def estimate(self, evidence: Evidence) -> Curve:
        target = chained_points(evidence.target, self.min_ftd)
        if target is evidence.target:
            return self.inner.estimate(evidence)
        curve = self.inner.estimate(Evidence(evidence.segment, target, evidence.reference))
        return tuple(HorizonEstimate(e.horizon, e.value, e.source, f"{e.reason}; {NOTE}") for e in curve)
