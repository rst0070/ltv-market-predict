import pandas as pd
import pytest

from ltv.data import load_cohort, load_reference
from ltv.evidence import Evidence, Points, c_evidence
from ltv.horizons import HORIZONS
from ltv.strategies.aurora import Aurora, reference_factors, shape_distance
from ltv.strategies.baseline import Baseline
from ltv.strategy import check_curve


def _evidence(counts, means, reference=None, segment="s"):
    pad = len(HORIZONS) - len(counts)
    return Evidence(segment, Points(tuple(counts) + (0,) * pad, tuple(means) + (None,) * pad), reference)


def _ref(market, values, segment="s", ftd=1000, value_type="observed"):
    """A reference curve: values for the first horizons, the rest missing."""
    rows = []
    for i, n in enumerate(HORIZONS):
        v = values[i] if i < len(values) else None
        rows.append({"market": market, "segment": segment, "horizon_days": n,
                     "ftd_count": ftd if v is not None else pd.NA, "vtd": v,
                     "value_type": value_type if v is not None else None})
    return pd.DataFrame(rows).astype({"ftd_count": "Int64", "vtd": "float64"})


# C reliable for 4 horizons (D7..D30) on a line rising 1 per step; Baseline extends it.
C_COUNTS, C_MEANS = [600] * 4 + [100], [1.0, 2.0, 3.0, 4.0, 99.0]


def test_without_reference_it_is_baseline():
    ev = _evidence(C_COUNTS, C_MEANS)
    assert [e.value for e in Aurora().estimate(ev)] == [e.value for e in Baseline().estimate(ev)]


def test_slower_reference_shape_wins_over_the_line():
    # factors x2,x1.5,x(4/3) match C; then x1.1 per step from D30, slower than the line
    ref = _ref("A", [1, 2, 3, 4, 4.4, 4.84, 5.324])
    curve = Aurora().estimate(_evidence(C_COUNTS, C_MEANS, ref))
    check_curve(curve)
    assert [e.value for e in curve[:4]] == [1.0, 2.0, 3.0, 4.0]
    assert curve[4].value == pytest.approx(4.4) and curve[5].value == pytest.approx(4.84)
    assert curve[4].source == "combined" and "A's observed growth" in curve[4].reason
    # past A's last observed point there is only the line
    assert curve[7].source == "c_extrapolated" and "A has no observed growth" in curve[7].reason
    assert "kept by owner decision D1" in curve[7].reason
    assert curve[7].value == Baseline().estimate(_evidence(C_COUNTS, C_MEANS))[7].value


def test_faster_reference_shape_is_capped_by_the_line():
    ref = _ref("A", [1, 2, 3, 4, 8, 16])
    curve = Aurora().estimate(_evidence(C_COUNTS, C_MEANS, ref))
    base = Baseline().estimate(_evidence(C_COUNTS, C_MEANS))
    assert [e.value for e in curve] == [e.value for e in base]
    assert "Baseline's line" in curve[4].reason
    assert curve[4].source == "c_extrapolated"  # the cap does not bind: labelled as Baseline's line


def test_closest_market_is_borrowed():
    near = _ref("A", [1, 2, 3, 4, 4.2])  # C's own factors exactly, then slow
    far = _ref("B", [1, 1.1, 1.2, 1.3, 1.31])  # different early shape, even slower later
    curve = Aurora().estimate(_evidence(C_COUNTS, C_MEANS, pd.concat([far, near])))
    assert curve[4].value == pytest.approx(4.2) and "A's" in curve[4].reason


def test_only_observed_reference_points_with_enough_ftds_count():
    extrapolated = _ref("A", [1, 2, 3, 4, 4.1], value_type="extrapolated")
    thin = _ref("B", [1, 2, 3, 4, 4.1], ftd=499)
    assert reference_factors(pd.concat([extrapolated, thin]), "s", 500) == {}
    assert reference_factors(_ref("A", [1, 2, 3, 4, 4.1], segment="other"), "s", 500) == {}


def test_shape_alone_when_baseline_has_no_line():
    ref = _ref("A", [1, 2, 3, 3.3])
    curve = Aurora().estimate(_evidence([600, 600, 600, 100], [1.0, 2.0, 3.0, 9.0], ref))
    check_curve(curve)
    assert curve[3].value == pytest.approx(3.3) and curve[3].source == "reference"
    assert all(e.value is None and e.source == "unavailable" for e in curve[4:])


def test_no_reliable_point_abstains_everywhere():
    curve = Aurora().estimate(_evidence([400], [1.0], _ref("A", [1, 2, 3])))
    assert all(e.value is None for e in curve)


def test_curve_never_decreases_after_the_last_reliable_point():
    ref = _ref("A", [1, 2, 3, 4, 3.0, 3.5])  # reference dips below C's D30 value
    curve = Aurora().estimate(_evidence(C_COUNTS, C_MEANS, ref))
    values = [e.value for e in curve if e.value is not None]
    assert values == sorted(values)


def test_shape_distance():
    assert shape_distance({14: 2.0}, {14: 2.0}) == 0
    assert shape_distance({14: 2.0}, {20: 2.0}) == float("inf")


def test_parameters_are_validated():
    with pytest.raises(ValueError, match="ref_min_ftd"):
        Aurora(ref_min_ftd=0)


def test_real_aurora_borrows_a_and_stays_at_or_below_baseline():
    cohort, reference = load_cohort(), load_reference()
    ev = c_evidence(cohort, reference, "segment_aurora")
    curve, base = Aurora().estimate(ev), Baseline().estimate(ev)
    check_curve(curve)
    assert "A's observed growth" in curve[HORIZONS.index(210)].reason
    assert all(e.value <= b.value + 1e-9 for e, b in zip(curve, base))
