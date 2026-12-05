"""Baseline: the existing production methodology (brief, "Existing methodology") as a Strategy.

Market C history only. Per horizon, the mean vtd of the segment's matured users is
reliable at >= min_ftd users. Reliable means get a running max. With >= min_points
reliable horizons, every later horizon is max(0, OLS line of vtd on horizon_days),
then a running max over the whole curve. Otherwise later horizons are unavailable.
"""

from itertools import accumulate

from ltv.evidence import Evidence
from ltv.horizons import HORIZONS, vtd_col
from ltv.strategy import Curve, HorizonEstimate, Strategy


def _positive_int(name: str, value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{name} must be a positive int, got {value!r}")
    return value


def _ols(xs: list[float], ys: list[float]) -> tuple[float, float]:
    """Intercept and slope of the unweighted least-squares line of ys on xs.
    A single distinct x gives slope 0 (a flat line through the mean)."""
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx if sxx else 0.0
    return my - slope * mx, slope


def _running_max(values: list[float]) -> list[float]:
    return list(accumulate(values, max))


class Baseline(Strategy):
    name = "baseline"

    def __init__(self, min_ftd: int = 500, min_points: int = 4):
        self.min_ftd = _positive_int("min_ftd", min_ftd)
        self.min_points = _positive_int("min_points", min_points)

    def estimate(self, evidence: Evidence, segment: str) -> Curve:
        cohort = evidence.cohort
        users = cohort.loc[cohort["segment"] == segment]
        if users.empty:
            reason = f"segment {segment!r} has no users in the cohort"
            return tuple(
                HorizonEstimate(horizon=n, value=None, source="unavailable", reason=reason)
                for n in HORIZONS
            )

        counts, means = {}, {}
        for n in HORIZONS:
            matured = users[vtd_col(n)].dropna()
            counts[n] = len(matured)
            means[n] = float(matured.mean()) if len(matured) else None

        # R is a prefix of HORIZONS under the Cohort invariant (counts never grow with N).
        reliable = [n for n in HORIZONS if counts[n] >= self.min_ftd]
        adj = dict(zip(reliable, _running_max([means[n] for n in reliable])))  # B-2

        if len(reliable) < self.min_points:
            return tuple(self._observed(n, counts[n], means[n], adj[n]) if n in adj
                         else self._unavailable(n, counts[n], len(reliable)) for n in HORIZONS)

        a, b = _ols([float(n) for n in reliable], [adj[n] for n in reliable])
        raw = [adj[n] if n in adj else max(0.0, a + b * n) for n in HORIZONS]
        values = dict(zip(HORIZONS, _running_max(raw)))  # B-3: one pass over the whole curve
        return tuple(
            self._observed(n, counts[n], means[n], values[n]) if n in adj
            else self._extrapolated(n, counts[n], len(reliable), values[n])
            for n in HORIZONS
        )

    def _observed(self, n: int, count: int, mean: float, value: float) -> HorizonEstimate:
        lifted = "lifted by the running max" if value > mean else "not lifted"
        reason = f"mean of {count} FTDs (raw {mean:.4f}), {lifted}"
        return HorizonEstimate(horizon=n, value=value, source="observed", reason=reason)

    def _extrapolated(self, n: int, count: int, points: int, value: float) -> HorizonEstimate:
        reason = (
            f"{count} FTDs < min_ftd {self.min_ftd}; OLS trend on "
            f"{points} reliable points, floored at 0, running max"
        )
        return HorizonEstimate(horizon=n, value=value, source="c_extrapolated", reason=reason)

    def _unavailable(self, n: int, count: int, points: int) -> HorizonEstimate:
        reason = (
            f"{count} FTDs < min_ftd {self.min_ftd}, and only {points} "
            f"reliable points < min_points {self.min_points}"
        )
        return HorizonEstimate(horizon=n, value=None, source="unavailable", reason=reason)
