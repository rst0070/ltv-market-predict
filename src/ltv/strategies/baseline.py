"""Baseline: the existing production methodology (brief, "Existing methodology") as a Strategy.

Market C history only. Per horizon, the mean vtd of the segment's matured users is
reliable at >= min_ftd users. Reliable means get a running max. With >= min_points
reliable horizons, every later horizon is max(0, OLS line of vtd on horizon_days),
then a running max over the whole curve. Otherwise later horizons are unavailable.
"""

from ltv.evidence import Evidence
from ltv.horizons import HORIZONS, vtd_col
from ltv.strategy import Curve, HorizonEstimate, Strategy


def _positive_int(name: str, value) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{name} must be a positive int, got {value!r}")
    return value


def _ols(xs: list[float], ys: list[float]) -> tuple[float, float]:
    """Intercept and slope of the unweighted least-squares line of ys on xs."""
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx if sxx else 0.0
    return my - slope * mx, slope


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
            return tuple(HorizonEstimate(n, None, "unavailable", reason) for n in HORIZONS)

        stats = {}
        for n in HORIZONS:
            col = users[vtd_col(n)].dropna()
            stats[n] = (len(col), float(col.mean()) if len(col) else None)

        # R is a prefix of HORIZONS under the Cohort invariant (counts never grow with N).
        reliable = [n for n in HORIZONS if stats[n][0] >= self.min_ftd]
        adj, running = {}, None
        for n in reliable:
            mean = stats[n][1]
            running = mean if running is None else max(running, mean)
            adj[n] = running

        trend = None
        if len(reliable) >= self.min_points:
            trend = _ols([float(n) for n in reliable], [adj[n] for n in reliable])

        curve, running = [], None
        for n in HORIZONS:
            count, mean = stats[n]
            if n in adj:
                running = adj[n]
                lifted = "lifted by the running max" if running > mean else "not lifted"
                reason = f"mean of {count} FTDs (raw {mean:.4f}), {lifted}"
                curve.append(HorizonEstimate(n, running, "observed", reason))
            elif trend is not None:
                a, b = trend
                running = max(running, max(0.0, a + b * n))
                reason = (
                    f"{count} FTDs < min_ftd {self.min_ftd}; OLS trend on "
                    f"{len(reliable)} reliable points, floored at 0, running max"
                )
                curve.append(HorizonEstimate(n, running, "c_extrapolated", reason))
            else:
                reason = (
                    f"{count} FTDs < min_ftd {self.min_ftd}, and only {len(reliable)} "
                    f"reliable points < min_points {self.min_points}"
                )
                curve.append(HorizonEstimate(n, None, "unavailable", reason))
        return tuple(curve)
