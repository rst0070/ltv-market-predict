"""Publish gate (D9, docs/specs/publish_gate.md): blank or flag cells stretched too far
from their anchor.

The anchor is the last horizon where an observed mean (>= min_ftd users) lifted the
running max. A cell's distance is horizon / anchor. Up to flag_above it is published,
up to blank_above it is published with a flag, beyond that it is left blank. The gate
never changes a value. Error bands come from Baseline on the A/B mask (calibrate).
"""

import math
from collections.abc import Iterable
from dataclasses import dataclass
from numbers import Real

import pandas as pd

from ltv.evaluate import Outcome, evaluate
from ltv.evidence import Evidence, Points
from ltv.fixtures import ab_mask_fixtures
from ltv.horizons import HORIZONS
from ltv.strategies.baseline import Baseline
from ltv.strategy import Curve, HorizonEstimate, Strategy

BAND_COLUMNS = ("lower", "upper", "cells", "median_ape", "mean_ape", "p80_ape", "share_off50", "median_signed")
EXPLAIN_COLUMNS = (
    "horizon", "inner_value", "inner_source", "anchor", "distance", "zone",
    "expected_error", "share_off50", "value", "source", "reason",
)


def _positive_real(name: str, value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, Real) or not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be a positive finite number, got {value!r}")
    return float(value)


def _positive_int(name: str, value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{name} must be a positive int, got {value!r}")
    return value


@dataclass(frozen=True)
class Rule:
    min_ftd: int = 500  # support rule used for the anchor (same as Baseline)
    flag_above: float = 2.0  # distance above this is flagged
    blank_above: float = 6.0  # distance above this is blank

    def __post_init__(self):
        _positive_int("min_ftd", self.min_ftd)
        flag = _positive_real("flag_above", self.flag_above)
        blank = _positive_real("blank_above", self.blank_above)
        if not flag < blank:
            raise ValueError(f"flag_above must be < blank_above, got {flag} and {blank}")

    def zone(self, distance: float) -> str:
        """G-5: edges are inclusive on the lower zone."""
        if distance <= self.flag_above:
            return "publish"
        return "flag" if distance <= self.blank_above else "blank"


def anchor(points: Points, min_ftd: int = 500) -> int | None:
    """G-1..G-3: the last horizon with >= min_ftd users whose mean is strictly above
    every earlier qualifying mean. None when no horizon qualifies."""
    best, at = None, None
    for n, count, mean in zip(HORIZONS, points.ftd_count, points.mean):
        if count >= min_ftd and (best is None or mean > best):
            best, at = mean, n
    return at


@dataclass(frozen=True, eq=False)
class Bands:
    """One row per distance bin (lower, upper]: its cell count and error figures."""

    edges: tuple[float, ...]
    table: pd.DataFrame

    def lookup(self, distance: float) -> pd.Series:
        """The row of the bin holding `distance`."""
        if not distance > 0:
            raise ValueError(f"distance must be > 0, got {distance!r}")
        for _, row in self.table.iterrows():
            if row["lower"] < distance <= row["upper"]:
                return row
        raise ValueError(f"no band holds distance {distance!r}")  # unreachable: the last bin is open


def _check_edges(edges, rule: Rule) -> tuple[float, ...]:
    edges = tuple(_positive_real("edge", e) for e in edges)
    if not edges or any(a >= b for a, b in zip(edges, edges[1:])):
        raise ValueError(f"edges must be non-empty and strictly increasing, got {edges}")
    if edges[0] != rule.flag_above or edges[-1] != rule.blank_above:
        raise ValueError(
            f"edges must start at flag_above {rule.flag_above:g} and end at "
            f"blank_above {rule.blank_above:g}, got {edges}"
        )
    return edges


def calibrate(
    reference: pd.DataFrame,
    segments: Iterable[str],
    last_known: Iterable[int] = (30, 60, 90, 120, 180),
    rule: Rule = Rule(),
    edges: Iterable[float] = (2.0, 3.0, 4.0, 6.0),
) -> Bands:
    """G-14..G-17: Baseline's error on the A/B mask, binned by distance from the anchor."""
    edges = _check_edges(edges, rule)
    last_known = tuple(_positive_int("last_known", n) for n in last_known)
    segments = set(segments)

    fixtures = ab_mask_fixtures(reference, last_known)
    anchors = {(f.id, s): anchor(e.target, rule.min_ftd) for f in fixtures for s, e in f.known.items()}
    scores = evaluate(Baseline(), fixtures)
    cells = scores.loc[
        (scores["outcome"] == Outcome.VALUED) & (scores["truth"] != 0) & scores["segment"].isin(segments)
    ].copy()
    cells["anchor"] = [anchors[(f, s)] for f, s in zip(cells["fixture_id"], cells["segment"])]
    cells = cells.dropna(subset=["anchor"])
    distance = cells["horizon"] / cells["anchor"]
    signed = (cells["estimate"] - cells["truth"]) / cells["truth"].abs()

    rows = []
    for lower, upper in zip((0.0,) + edges, edges + (math.inf,)):
        inside = (distance > lower) & (distance <= upper)
        ape = cells.loc[inside, "pct_err"]
        if ape.empty:
            raise ValueError(f"no calibration cells in distance bin ({lower:g}, {upper:g}]")
        rows.append({
            "lower": lower, "upper": upper, "cells": len(ape),
            "median_ape": ape.median(), "mean_ape": ape.mean(), "p80_ape": ape.quantile(0.8),
            "share_off50": (ape > 0.5).mean(), "median_signed": signed[inside].median(),
        })
    return Bands(edges, pd.DataFrame(rows, columns=list(BAND_COLUMNS)))


def _gate(curve: Curve, evidence: Evidence, bands: Bands, rule: Rule) -> list[tuple[HorizonEstimate, dict]]:
    """Each cell's gated estimate with its working. explain and Gated both use this."""
    nan = float("nan")
    at = anchor(evidence.target, rule.min_ftd)
    users = None if at is None else evidence.target.ftd_count[HORIZONS.index(at)]
    out = []
    for e in curve:
        work = {"anchor": nan, "distance": nan, "zone": "publish", "expected_error": nan, "share_off50": nan}
        gated = e
        if at is not None:
            d = e.horizon / at
            band = bands.lookup(d)
            zone = rule.zone(d)
            work = {"anchor": at, "distance": d, "zone": zone,
                    "expected_error": band["mean_ape"], "share_off50": band["share_off50"]}
            figures = (f"expected error {band['mean_ape']:.2f}, "
                       f"{band['share_off50']:.0%} of such cells off by more than half")
            if e.source == "unavailable" or zone == "publish":
                pass  # G-8
            elif zone == "flag":
                note = f"; flag: {d:.1f}x its anchor D{at} ({users} users), {figures}"
                if not e.reason.endswith(note):  # a second pass changes nothing (G-12)
                    gated = HorizonEstimate(e.horizon, e.value, e.source, e.reason + note)
            else:
                reason = (f"gate: D{e.horizon} is {d:.1f}x its anchor D{at} ({users} users), "
                          f"over {rule.blank_above:g}x; {figures}. "
                          "Reader convention: hold the last published value")
                gated = HorizonEstimate(e.horizon, None, "unavailable", reason)
        out.append((gated, work))
    return out


def explain(curve: Curve, evidence: Evidence, bands: Bands, rule: Rule = Rule()) -> pd.DataFrame:
    """G-18: one row per horizon, the gate's working and its result."""
    rows = [
        {"horizon": e.horizon, "inner_value": inner.value, "inner_source": inner.source, **work,
         "value": e.value, "source": e.source, "reason": e.reason}
        for inner, (e, work) in zip(curve, _gate(curve, evidence, bands, rule))
    ]
    return pd.DataFrame(rows, columns=list(EXPLAIN_COLUMNS))


class Gated(Strategy):
    """The inner strategy's curve with the publish gate applied (G-7..G-12)."""

    name = "gated"  # placeholder; each instance sets f"{inner.name}+gate"

    def __init__(self, inner: Strategy, bands: Bands, rule: Rule = Rule()):
        self.inner, self.bands, self.rule = inner, bands, rule
        self.name = f"{inner.name}+gate"

    def estimate(self, evidence: Evidence) -> Curve:
        curve = self.inner.estimate(evidence)
        return tuple(e for e, _ in _gate(curve, evidence, self.bands, self.rule))


def coverage(curve: Curve) -> float:
    """G-19: the share of the 17 cells with a value."""
    return sum(e.value is not None for e in curve) / len(HORIZONS)


def score_zones(scores: pd.DataFrame, fixtures, rule: Rule = Rule()) -> pd.DataFrame:
    """G-20: a ScoreTable with each row's anchor, distance and zone, from its fixture's
    own known points."""
    by_id = {f.id: f for f in fixtures}
    out = scores.copy()
    anchors = [anchor(by_id[f].known[s].target, rule.min_ftd) for f, s in zip(out["fixture_id"], out["segment"])]
    out["anchor"] = [float("nan") if a is None else a for a in anchors]
    out["distance"] = out["horizon"] / out["anchor"]
    out["zone"] = [rule.zone(d) if pd.notna(d) else "publish" for d in out["distance"]]
    return out
