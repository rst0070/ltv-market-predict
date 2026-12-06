import math

import pandas as pd
import pytest

from ltv.evaluate import CURVE_COLUMNS, SUMMARY_COLUMNS, Outcome, by_segment, curve_scores, overall


def _row(fixture_id, segment, horizon, estimate, truth, kind="ab_mask", strategy="s", truth_n=100):
    valued = estimate is not None
    return {
        "fixture_id": fixture_id, "kind": kind, "segment": segment, "horizon": horizon,
        "strategy": strategy, "estimate": estimate if valued else math.nan, "truth": truth,
        "truth_n": truth_n,
        "abs_err": abs(estimate - truth) if valued else math.nan,
        "outcome": Outcome.VALUED if valued else Outcome.ABSTAINED,
    }


def test_curve_score_is_wape_and_signed_bias_over_hidden_horizons():
    scores = pd.DataFrame([
        _row("f1", "x", 90, 12.0, 10.0),  # +2
        _row("f1", "x", 120, 15.0, 20.0, truth_n=7),  # -5
        _row("f1", "y", 90, -1.0, -4.0),  # +3 on a negative truth
    ])

    curves = curve_scores(scores)

    assert list(curves.columns) == list(CURVE_COLUMNS)
    x = curves.set_index("segment").loc["x"]
    assert (x.fixture_id, x.kind, x.strategy, x.cells, x.abstained) == ("f1", "ab_mask", "s", 2, 0)
    assert x.min_truth_n == 7  # the thinnest truth cell behind this curve
    assert x.wape == pytest.approx((2 + 5) / (10 + 20))
    assert x.bias == pytest.approx((2 - 5) / (10 + 20))
    y = curves.set_index("segment").loc["y"]
    assert y.wape == pytest.approx(3 / 4) and y.bias == pytest.approx(3 / 4)


def test_a_curve_with_any_abstention_gets_no_wape():
    # Scoring only the valued cells would reward leaving the hard horizons blank.
    scores = pd.DataFrame([_row("f1", "x", 90, 12.0, 10.0), _row("f1", "x", 120, None, 20.0)])

    curve = curve_scores(scores).iloc[0]

    assert (curve.cells, curve.abstained) == (2, 1)
    assert math.isnan(curve.wape) and math.isnan(curve.bias)


def test_a_curve_whose_truth_sums_to_zero_gets_no_wape():
    curve = curve_scores(pd.DataFrame([_row("f1", "x", 90, 1.0, 0.0)])).iloc[0]
    assert math.isnan(curve.wape)


SCORES = pd.DataFrame([
    _row("a1", "x", 90, 11.0, 10.0),  # wape 0.1
    _row("a2", "x", 90, 13.0, 10.0),  # wape 0.3
    _row("a3", "x", 90, 4.0, 10.0),  # wape 0.6, bias -0.6
    _row("a4", "x", 90, None, 10.0),  # abstained: not in the median
    _row("a5", "y", 90, 30.0, 10.0, truth_n=3),  # wape 2.0, another segment
    _row("b1", "x", 90, 20.0, 10.0, kind="backtest"),  # wape 1.0
])


def test_by_segment_is_the_median_curve_per_segment_test_and_strategy():
    table = by_segment(curve_scores(SCORES))

    assert list(table.columns) == list(SUMMARY_COLUMNS)
    assert table.index.names == ["segment", "kind", "strategy"]
    x = table.loc[("x", "ab_mask", "s")]
    assert (x.curves, x.scored) == (4, 3)
    assert x.median_wape == pytest.approx(0.3)
    assert x.median_bias == pytest.approx(0.1)
    assert x.share_too_high == pytest.approx(2 / 3)
    assert x.min_truth_n == 100
    y = table.loc[("y", "ab_mask", "s")]
    assert y.median_wape == pytest.approx(2.0) and y.min_truth_n == 3
    assert table.loc[("x", "backtest", "s")].median_wape == pytest.approx(1.0)


def test_overall_pools_segments_and_is_only_a_reference():
    table = overall(curve_scores(SCORES))

    assert list(table.columns) == list(SUMMARY_COLUMNS)
    ab = table.loc[("ab_mask", "s")]
    assert (ab.curves, ab.scored) == (5, 4)
    assert ab.median_wape == pytest.approx((0.3 + 0.6) / 2)
