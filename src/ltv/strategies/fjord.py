"""Fjord's strategy: C where it is reliable, otherwise the same segment's observed level in the mature markets.

The fjord segment's own adjustment (notebook 03, fjord section). Self-contained: it
imports only the shared core (Baseline, the contract), never another segment's file.

1. Reliable C points (>= min_ftd users) are kept as Baseline keeps them (running max).
2. Every other horizon takes the same segment's reference value at that horizon: the
   mean over the markets that have one. Only `observed` reference points with
   >= ref_min_ftd FTDs count, so extrapolated rows (made by Baseline) are never borrowed.
   This is a level, not a shape: it needs no reliable C point to anchor on. When only
   one market has the value, the reason says so (nothing cross-checks it).
3. Where no market has such a value, Baseline's line is kept (owner decision D1, docs/decisions.md),
   and the reason says so. Where there is no line either, the horizon is unavailable.
4. A running max over the whole curve, as in production.
"""

import pandas as pd

from ltv.evidence import Evidence
from ltv.horizons import HORIZONS
from ltv.strategies.baseline import Baseline, _positive_int
from ltv.strategy import Curve, HorizonEstimate, Strategy

Levels = dict[int, float]  # horizon -> vtd


def reference_levels(reference: pd.DataFrame | None, segment: str, min_ftd: int) -> dict[str, Levels]:
    """Each market's usable values for `segment`: observed, ftd_count >= min_ftd, with a
    value. Markets with no usable point are left out."""
    if reference is None or reference.empty:
        return {}
    out = {}
    rows = reference[reference["segment"] == segment]
    for market, curve in rows.groupby("market", sort=True):
        usable = {
            int(row["horizon_days"]): float(row["vtd"])
            for _, row in curve.iterrows()
            if row["value_type"] == "observed"
            and pd.notna(row["ftd_count"]) and row["ftd_count"] >= min_ftd
            and pd.notna(row["vtd"])
        }
        if usable:
            out[str(market)] = usable
    return out


class Fjord(Strategy):
    name = "fjord"

    def __init__(self, min_ftd: int = 500, min_points: int = 4, ref_min_ftd: int = 500):
        self.min_ftd = _positive_int("min_ftd", min_ftd)
        self.min_points = _positive_int("min_points", min_points)
        self.ref_min_ftd = _positive_int("ref_min_ftd", ref_min_ftd)

    def estimate(self, evidence: Evidence) -> Curve:
        counts = dict(zip(HORIZONS, evidence.target.ftd_count))
        base = Baseline(self.min_ftd, self.min_points).estimate(evidence)
        observed = {e.horizon: e for e in base if e.source == "observed"}
        line = {e.horizon: e.value for e in base if e.source == "c_extrapolated"}
        levels = reference_levels(evidence.reference, evidence.segment, self.ref_min_ftd)

        out, prev = [], None
        for n in HORIZONS:
            e = observed[n] if n in observed else self._later(n, counts[n], levels, line.get(n))
            if e.value is not None and prev is not None and e.value < prev:
                e = HorizonEstimate(n, prev, e.source, e.reason + f"; lifted by the running max to {prev:.4f}")
            out.append(e)
            prev = e.value if e.value is not None else prev
        return tuple(out)

    def _later(self, n: int, count: int, levels: dict[str, Levels], line: float | None) -> HorizonEstimate:
        why = f"{count} FTDs < min_ftd {self.min_ftd}"
        values = {m: lv[n] for m, lv in levels.items() if n in lv}
        if values:
            value = sum(values.values()) / len(values)
            parts = ", ".join(f"{m} {v:.4f}" for m, v in values.items())
            what = "mean of" if len(values) > 1 else "one market only (not cross-checked):"
            return HorizonEstimate(n, value, "reference",
                                   f"{why}; same segment's reference level, {what} {parts} "
                                   f"(observed, >= {self.ref_min_ftd} FTDs)")
        past = "no reference curve for this segment" if not levels else f"no observed reference value at D{n}"
        if line is not None:
            return HorizonEstimate(n, line, "c_extrapolated",
                                   f"{why}; {past}: Baseline's line, kept by owner decision D1")
        return HorizonEstimate(n, None, "unavailable",
                               f"{why}; {past}, and no Baseline line (< {self.min_points} reliable points)")
