"""Harbor's strategy: C where it is reliable, otherwise the same segment's observed level in
the mature markets, and otherwise unavailable with the reason spelled out.

The harbor segment's own adjustment (notebook 03, harbor section). Self-contained: it
imports only the shared core (Baseline, the contract), never another segment's file.

1. Reliable C points (>= min_ftd users) are kept as Baseline keeps them (running max).
2. Every other horizon takes the mean of the same segment's reference values at that
   horizon, over the markets that have one. Only `observed` reference points with
   >= ref_min_ftd FTDs count, so extrapolated rows (made by Baseline) and thin rows are
   never borrowed. When only one market has the value, the reason says it is not
   cross-checked.
3. Where no market has such a value, Baseline's line is kept (owner decision D1, docs/decisions.md);
   where there is no line either, the horizon is unavailable. Either way the reason says
   what the reference lacks at that horizon: no curve for the segment, a value on too
   few FTDs (named, with its count), an extrapolated value, or no value at all.
4. A running max over the whole curve, as in production.

For harbor today this gives B's level from D7 to D270 (B alone: A's harbor never has
500 FTDs) and unavailable from D300 (B is extrapolated there, A is thin, and C has no
reliable point for a line).
"""

import pandas as pd

from ltv.evidence import Evidence
from ltv.horizons import HORIZONS
from ltv.strategies.baseline import Baseline, _positive_int
from ltv.strategy import Curve, HorizonEstimate, Strategy

Levels = dict[int, float]  # horizon -> vtd


def segment_rows(reference: pd.DataFrame | None, segment: str) -> pd.DataFrame:
    """The reference rows of `segment` (empty when there is no reference)."""
    if reference is None or reference.empty:
        return pd.DataFrame(columns=["market", "segment", "horizon_days", "ftd_count", "vtd", "value_type"])
    return reference[reference["segment"] == segment]


def reference_levels(reference: pd.DataFrame | None, segment: str, min_ftd: int) -> dict[str, Levels]:
    """Each market's usable values for `segment`: observed, ftd_count >= min_ftd, with a
    value. Markets with no usable point are left out."""
    out = {}
    for market, curve in segment_rows(reference, segment).groupby("market", sort=True):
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


def reference_gap(reference: pd.DataFrame | None, segment: str, n: int, min_ftd: int) -> str:
    """Why the reference gives no usable value for `segment` at horizon n."""
    rows = segment_rows(reference, segment)
    if rows.empty:
        return "no reference curve for this segment"
    parts = []
    for market, curve in rows.groupby("market", sort=True):
        at = curve[(curve["horizon_days"] == n) & curve["vtd"].notna()]
        if at.empty:
            parts.append(f"{market} has no value at D{n}")
            continue
        row = at.iloc[0]
        if row["value_type"] != "observed":
            parts.append(f"{market} is {row['value_type']} at D{n}")
        else:
            ftd = "unknown" if pd.isna(row["ftd_count"]) else int(row["ftd_count"])
            parts.append(f"{market} {float(row['vtd']):.4f} on {ftd} FTDs < ref_min_ftd {min_ftd}")
    return "no usable reference value (" + "; ".join(parts) + ")"


class Harbor(Strategy):
    name = "harbor"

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
            e = observed[n] if n in observed else self._later(evidence, n, counts[n], len(observed), levels, line.get(n))
            if e.value is not None and prev is not None and e.value < prev:
                e = HorizonEstimate(n, prev, e.source, e.reason + f"; lifted by the running max to {prev:.4f}")
            out.append(e)
            prev = e.value if e.value is not None else prev
        return tuple(out)

    def _later(self, evidence: Evidence, n: int, count: int, reliable: int,
               levels: dict[str, Levels], line: float | None) -> HorizonEstimate:
        why = f"{count} FTDs < min_ftd {self.min_ftd}"
        values = {m: lv[n] for m, lv in levels.items() if n in lv}
        if values:
            value = sum(values.values()) / len(values)
            parts = ", ".join(f"{m} {v:.4f}" for m, v in values.items())
            what = "mean of" if len(values) > 1 else "one market only (not cross-checked):"
            return HorizonEstimate(n, value, "reference",
                                   f"{why}; same segment's reference level, {what} {parts} "
                                   f"(observed, >= {self.ref_min_ftd} FTDs)")
        gap = reference_gap(evidence.reference, evidence.segment, n, self.ref_min_ftd)
        if line is not None:
            return HorizonEstimate(n, line, "c_extrapolated",
                                   f"{why}; {gap}: Baseline's line, kept by owner decision D1")
        return HorizonEstimate(n, None, "unavailable",
                               f"{why}; {gap}; and no Baseline line "
                               f"({reliable} reliable points < min_points {self.min_points})")
