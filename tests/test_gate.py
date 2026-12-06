import math

import pandas as pd
import pytest

from ltv.data import load_cohort, load_reference
from ltv.evaluate import evaluate
from ltv.evidence import Evidence, Points, c_evidence
from ltv.fixtures import ab_mask_fixtures
from ltv.gate import Bands, Gated, Rule, anchor, calibrate, coverage, explain, score_zones
from ltv.horizons import HORIZONS
from ltv.strategies.baseline import Baseline
from ltv.strategy import check_curve
from stubs import curve_of

C_SEGMENTS = [f"segment_{s}" for s in ("aurora", "borealis", "cobalt", "dune", "ember", "fjord", "grove", "harbor")]


def _points(counts, means):
    return Points(tuple(counts), tuple(None if c == 0 else m for c, m in zip(counts, means)))


def _bands():
    """Hand-made bands: mean_ape 0.1 * bin number, share_off50 0.05 * bin number."""
    edges = (2.0, 3.0, 4.0, 6.0)
    rows = [
        {"lower": lo, "upper": hi, "cells": 10, "median_ape": 0.1 * i, "mean_ape": 0.1 * i,
         "p80_ape": 0.1 * i, "share_off50": 0.05 * i, "median_signed": 0.0}
        for i, (lo, hi) in enumerate(zip((0.0,) + edges, edges + (math.inf,)), start=1)
    ]
    return Bands(edges, pd.DataFrame(rows))


def _evidence_anchored_at(n, users=1000):
    """Points rising up to horizon n with `users` FTDs, nothing after."""
    counts = [users if h <= n else 0 for h in HORIZONS]
    return Evidence("s", _points(counts, [float(h) for h in HORIZONS]), pd.DataFrame())


# --- anchor and Rule ---------------------------------------------------------------

def test_anchor_is_last_strict_lift_among_supported_horizons():
    counts = [1000] * 6 + [10] * 11  # D7..D50 supported
    means = [-1.0, 3.0, 3.0, 2.0, 5.0, 4.0] + [99.0] * 11
    assert anchor(_points(counts, means)) == 40  # ties and drops do not lift; D60+ unsupported
    assert anchor(_points([1000] + [0] * 16, [-2.0] + [None] * 16)) == 7  # negative first mean
    assert anchor(_points([499] * 17, [1.0] * 17)) is None
    assert anchor(_points([499] * 17, [1.0] * 17), min_ftd=499) == 7


@pytest.mark.parametrize("kwargs", [
    {"min_ftd": 0}, {"min_ftd": True}, {"flag_above": 0}, {"flag_above": "2"},
    {"flag_above": 6.0}, {"blank_above": float("inf")},
])
def test_rule_rejects_bad_values(kwargs):
    with pytest.raises(ValueError):
        Rule(**kwargs)


def test_zone_edges_are_inclusive_on_the_lower_zone():
    rule = Rule()
    assert [rule.zone(d) for d in (1.0, 2.0, 2.01, 6.0, 6.0 + 1e-9)] == ["publish", "publish", "flag", "flag", "blank"]


# --- the gated curve ---------------------------------------------------------------

def test_gate_publishes_flags_and_blanks_by_distance():
    evidence = _evidence_anchored_at(30, users=1234)
    inner = curve_of(lambda n: float(n))
    curve = Gated(Baseline(), _bands()).estimate(evidence)  # Baseline: needs >= 4 points, has 4
    check_curve(curve)
    by = {e.horizon: e for e in curve}

    assert "flag" not in by[60].reason  # exactly 2.0x: publish
    assert "; flag: 3.0x its anchor D30 (1234 users), expected error 0.20, 10% of such cells off by more than half" in by[90].reason
    assert by[180].value is not None and "flag: 6.0x" in by[180].reason
    assert by[210].value is None and by[210].source == "unavailable"
    assert by[210].reason == (
        "gate: D210 is 7.0x its anchor D30 (1234 users), over 6x; expected error 0.50, "
        "25% of such cells off by more than half. Reader convention: hold the last published value"
    )

    # values never change, and the table agrees with the curve
    table = explain(inner, evidence, _bands())
    assert list(table["zone"].iloc[[3, 6, 7, 10, 11]]) == ["publish", "publish", "flag", "flag", "blank"]
    for row in table.itertuples():
        assert row.value is None or math.isnan(row.value) or row.value == row.inner_value


def test_gate_is_idempotent_and_leaves_unavailable_and_unanchored_curves_alone():
    bands = _bands()
    evidence = _evidence_anchored_at(30)
    once = Gated(Baseline(), bands)
    twice = Gated(once, bands)
    assert twice.estimate(evidence) == once.estimate(evidence)
    assert twice.name == "baseline+gate+gate"

    blank_inner = curve_of(lambda n: None)
    assert tuple(explain(blank_inner, evidence, bands)["reason"]) == ("stub",) * 17

    unanchored = Evidence("s", _points([10] * 17, [1.0] * 17), pd.DataFrame())
    table = explain(curve_of(float), unanchored, bands)
    assert (table["zone"] == "publish").all() and table["anchor"].isna().all()
    assert coverage(curve_of(lambda n: None if n > 30 else 1.0)) == 4 / 17


# --- on the supplied data ----------------------------------------------------------

@pytest.fixture(scope="module")
def reference():
    return load_reference()


def test_calibrate_reproduces_table_3a(reference):
    table = calibrate(reference, C_SEGMENTS).table
    assert list(table["cells"]) == [136, 73, 37, 41, 55]
    assert list(table["mean_ape"].round(2)) == [0.18, 0.30, 0.37, 0.47, 0.67]
    assert list(table["share_off50"].round(2)) == [0.05, 0.15, 0.22, 0.32, 0.60]


def test_calibrate_leave_one_out_and_bad_edges(reference):
    full = calibrate(reference, C_SEGMENTS).table["cells"].sum()
    without = calibrate(reference, [s for s in C_SEGMENTS if s != "segment_aurora"]).table["cells"].sum()
    assert without < full
    with pytest.raises(ValueError, match="flag_above"):
        calibrate(reference, C_SEGMENTS, edges=(3.0, 6.0))
    with pytest.raises(ValueError, match="no calibration cells"):
        calibrate(reference, C_SEGMENTS, rule=Rule(blank_above=40.0), edges=(2.0, 30.0, 40.0))


def test_gate_on_market_c(reference):
    cohort = load_cohort()
    bands = calibrate(reference, C_SEGMENTS)
    expected = {
        "segment_aurora": ([270, 300, 330, 360], []),
        "segment_borealis": ([90, 120, 150, 180], [210, 240, 270, 300, 330, 360]),
        "segment_cobalt": ([150, 180, 210, 240, 270, 300, 330, 360], []),
        "segment_dune": ([], []),
    }
    for segment, (flagged, blank) in expected.items():
        table = explain(Baseline().estimate(c_evidence(cohort, reference, segment)),
                        c_evidence(cohort, reference, segment), bands)
        assert list(table.loc[table["zone"] == "flag", "horizon"]) == flagged, segment
        assert list(table.loc[table["zone"] == "blank", "horizon"]) == blank, segment


def test_score_zones_adds_anchor_distance_and_zone(reference):
    fixtures = ab_mask_fixtures(reference, (30,))
    scores = score_zones(evaluate(Baseline(), fixtures), fixtures)
    assert {"anchor", "distance", "zone"} <= set(scores.columns)
    assert (scores["distance"] == scores["horizon"] / scores["anchor"]).all()
    assert set(scores["zone"]) <= {"publish", "flag", "blank"}
