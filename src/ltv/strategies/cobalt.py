"""Cobalt's strategy: Baseline, never raised, and flagged where C's own data stopped growing.

The cobalt segment's own adjustment (notebook 03, cobalt section). Self-contained: it
imports only the shared core (Baseline, the contract), never another segment's file.

1. Reliable C points (>= min_ftd users) are kept as Baseline keeps them (running max).
   A reliable mean that falls below the running max is held at it, as in production.
2. Shape: of the same segment's curves in evidence.reference, take the one whose step
   factors (vtd_b / vtd_a) are closest to C's own over the steps both have. Only
   `observed` reference points with >= ref_min_ftd FTDs and a positive value count, so
   extrapolated rows (made by Baseline) are never borrowed. From C's last reliable value,
   chain that market's factors forward until its first missing factor. Each later
   horizon takes the lower of that and Baseline's line, so the curve never goes above
   Baseline (cobalt's line is already too high on every C backtest curve).
3. Past the shape (no observed reference growth), Baseline's line is kept (owner decision
   D1, docs/decisions.md), and the reason says so. When C's last reliable mean is below the running
   max, the reason also says that C's own reliable data have not grown since the peak.
   Where there is no line, the horizon is unavailable.
4. A running max over the whole curve, as in production.
"""

import math

import pandas as pd

from ltv.evidence import Evidence
from ltv.horizons import HORIZONS
from ltv.strategies.baseline import Baseline, _positive_int
from ltv.strategy import Curve, HorizonEstimate, Strategy

Factors = dict[int, float]  # horizon b -> vtd_b / vtd_a, a being the horizon before b


def reference_factors(reference: pd.DataFrame | None, segment: str, min_ftd: int) -> dict[str, Factors]:
    """Step factors of each market's curve for `segment`, from usable points only:
    observed, ftd_count >= min_ftd, vtd > 0. A step needs both of its ends usable.
    Markets with no usable step are left out."""
    if reference is None or reference.empty:
        return {}
    out = {}
    rows = reference[reference["segment"] == segment]
    for market, curve in rows.groupby("market", sort=True):
        curve = curve.set_index("horizon_days")
        usable = {
            int(n): float(row["vtd"])
            for n, row in curve.iterrows()
            if row["value_type"] == "observed"
            and pd.notna(row["ftd_count"]) and row["ftd_count"] >= min_ftd
            and pd.notna(row["vtd"]) and row["vtd"] > 0
        }
        factors = {b: usable[b] / usable[a] for a, b in zip(HORIZONS, HORIZONS[1:]) if a in usable and b in usable}
        if factors:
            out[str(market)] = factors
    return out


def own_factors(values: dict[int, float]) -> Factors:
    """Step factors between consecutive reliable horizons, where both values are positive."""
    hs = sorted(values)
    return {b: values[b] / values[a] for a, b in zip(hs, hs[1:])
            if HORIZONS.index(b) == HORIZONS.index(a) + 1 and values[a] > 0 and values[b] > 0}


def shape_distance(own: Factors, ref: Factors) -> float:
    """Mean |log(own / ref)| over the steps both have; inf when they share none."""
    common = [n for n in own if n in ref]
    if not common:
        return math.inf
    return sum(abs(math.log(own[n] / ref[n])) for n in common) / len(common)


def held_since(means: dict[int, float], values: dict[int, float]) -> int | None:
    """The horizon where the running max was last set, if the last reliable mean is below
    it (C's own reliable data have fallen from their peak); otherwise None."""
    last = max(values)
    if means[last] >= values[last]:
        return None
    return min(n for n in values if values[n] == values[last])


class Cobalt(Strategy):
    name = "cobalt"

    def __init__(self, min_ftd: int = 500, min_points: int = 4, ref_min_ftd: int = 500):
        self.min_ftd = _positive_int("min_ftd", min_ftd)
        self.min_points = _positive_int("min_points", min_points)
        self.ref_min_ftd = _positive_int("ref_min_ftd", ref_min_ftd)

    def estimate(self, evidence: Evidence) -> Curve:
        counts = dict(zip(HORIZONS, evidence.target.ftd_count))
        means = dict(zip(HORIZONS, evidence.target.mean))
        base = Baseline(self.min_ftd, self.min_points).estimate(evidence)
        observed = {e.horizon: e for e in base if e.source == "observed"}
        line = {e.horizon: e.value for e in base if e.source == "c_extrapolated"}
        if not observed:
            return base  # no C level to anchor on: every horizon is Baseline's unavailable

        values = {n: e.value for n, e in observed.items()}
        last = max(values)
        market, shape = self._shape(evidence, values, last)
        peak = held_since(means, values)
        held = "" if peak is None else (
            f"; C's own reliable data have not grown since D{peak} "
            f"(D{last} mean {means[last]:.4f} < held {values[last]:.4f})")

        out, prev = [], None
        for n in HORIZONS:
            if n in observed:
                e = observed[n]
            else:
                e = self._later(n, counts[n], market, shape.get(n), shape, line.get(n), last, held)
            if e.value is not None and prev is not None and e.value < prev:
                e = HorizonEstimate(n, prev, e.source, e.reason + f"; lifted by the running max to {prev:.4f}")
            out.append(e)
            prev = e.value if e.value is not None else prev
        return tuple(out)

    def _shape(self, evidence: Evidence, values: dict[int, float], last: int) -> tuple[str | None, dict[int, float]]:
        """The closest market and its chained values after `last` (empty if none)."""
        refs = reference_factors(evidence.reference, evidence.segment, self.ref_min_ftd)
        if not refs or values[last] <= 0:
            return None, {}
        own = own_factors(values)
        market = min(sorted(refs), key=lambda m: shape_distance(own, refs[m]))
        chained, v = {}, values[last]
        for n in HORIZONS[HORIZONS.index(last) + 1:]:
            if n not in refs[market]:
                break
            v *= refs[market][n]
            chained[n] = v
        return market, chained

    def _later(self, n: int, count: int, market: str | None, value: float | None, shape: dict[int, float],
               line: float | None, last: int, held: str) -> HorizonEstimate:
        why = f"{count} FTDs < min_ftd {self.min_ftd}"
        shape_why = f"D{last} value x {market}'s observed growth"
        if value is not None and line is not None:
            if value <= line:
                return HorizonEstimate(n, value, "combined",
                                       f"{why}; {shape_why} ({value:.4f}), below Baseline's line ({line:.4f})")
            return HorizonEstimate(n, line, "combined",
                                   f"{why}; Baseline's line ({line:.4f}), below {shape_why} ({value:.4f})")
        if value is not None:
            return HorizonEstimate(n, value, "reference",
                                   f"{why}; {shape_why}; Baseline has no line (< {self.min_points} reliable points)")
        if market is None:
            past = "no usable reference curve for this segment"
        elif shape:
            past = f"past {market}'s last observed growth (D{max(shape)})"
        else:
            past = f"{market} has no observed growth from D{last}"
        if line is not None:
            return HorizonEstimate(n, line, "c_extrapolated",
                                   f"{why}; {past}: Baseline's line, kept by owner decision D1{held}")
        return HorizonEstimate(n, None, "unavailable",
                               f"{why}; {past}, and no Baseline line (< {self.min_points} reliable points)")
