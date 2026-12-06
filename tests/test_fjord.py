import pandas as pd
import pytest

from ltv.data import load_cohort, load_reference
from ltv.evidence import Evidence, Points, c_evidence
from ltv.fixtures import ab_mask_fixture
from ltv.horizons import HORIZONS
from ltv.strategies.baseline import Baseline
from ltv.strategies.fjord import Fjord, reference_levels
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
B = [3, 4, 5, 6, 7, 8, 9]


def test_contract_17_horizons_and_every_none_has_a_reason():
    for ev in (_evidence(C_COUNTS, C_MEANS), _evidence(C_COUNTS, C_MEANS, _ref("B", B)),
               _evidence([400], [1.0]), _evidence([400], [1.0], _ref("B", B)),
               _evidence([400] * 3, [1.0, 2.0, 3.0], pd.concat([_ref("A", B), _ref("B", B)]))):
        curve = Fjord().estimate(ev)
        check_curve(curve)
        assert len(curve) == 17
        assert all(e.reason.strip() for e in curve)
        assert all(e.reason.strip() and e.source == "unavailable" for e in curve if e.value is None)


def test_no_reliable_c_point_takes_the_one_market_and_says_so():
    curve = Fjord().estimate(_evidence([400] * 3, [50.0, 60.0, 70.0], _ref("B", B)))
    assert [e.value for e in curve[:7]] == pytest.approx(B)
    assert all(e.source == "reference" for e in curve[:7])
    assert "one market only (not cross-checked): B 3.0000" in curve[0].reason
    assert "400 FTDs < min_ftd 500" in curve[0].reason


def test_two_markets_take_the_mean():
    curve = Fjord().estimate(_evidence([400], [1.0], pd.concat([_ref("A", [1, 2]), _ref("B", B)])))
    assert curve[0].value == pytest.approx(2) and "mean of A 1.0000, B 3.0000" in curve[0].reason


def test_thin_c_points_are_never_used():
    low = Fjord().estimate(_evidence([499] * 3, [-100.0, -100.0, -100.0], _ref("B", B)))
    high = Fjord().estimate(_evidence([499] * 3, [100.0, 100.0, 100.0], _ref("B", B)))
    assert [e.value for e in low] == [e.value for e in high]


def test_reliable_c_points_are_kept_and_the_level_never_falls_below_them():
    curve = Fjord().estimate(_evidence(C_COUNTS, C_MEANS, _ref("B", [1, 2, 3, 4, 3.5, 4.5, 7])))
    assert [e.source for e in curve[:4]] == ["observed"] * 4
    assert [e.value for e in curve[4:7]] == pytest.approx([4.0, 4.5, 7.0])
    assert curve[4].source == "reference" and "lifted by the running max to 4.0000" in curve[4].reason


def test_only_observed_reference_points_with_enough_ftds_count():
    assert reference_levels(pd.concat([_ref("A", B, value_type="extrapolated"), _ref("B", B, ftd=499)]), "s", 500) == {}
    assert reference_levels(_ref("B", B, segment="other"), "s", 500) == {}
    curve = Fjord(ref_min_ftd=1001).estimate(_evidence([400], [1.0], _ref("B", B)))
    assert all(e.value is None and "no reference curve" in e.reason for e in curve)


def test_without_reference_it_is_baseline_and_says_so():
    ev = _evidence(C_COUNTS, C_MEANS)
    curve = Fjord().estimate(ev)
    assert [e.value for e in curve] == [e.value for e in Baseline().estimate(ev)]
    assert curve[4].source == "c_extrapolated" and "kept by owner decision D1" in curve[4].reason


def test_past_the_reference_then_line_or_unavailable_with_reason():
    curve = Fjord().estimate(_evidence(C_COUNTS, C_MEANS, _ref("B", B)))
    assert curve[7].source == "c_extrapolated" and "no observed reference value at D90" in curve[7].reason
    curve = Fjord().estimate(_evidence([400], [1.0], _ref("B", B)))
    assert all(e.value is None and "no Baseline line" in e.reason for e in curve[7:])


def test_curve_never_decreases():
    values = [e.value for e in Fjord().estimate(_evidence([400], [1.0], _ref("B", [5, 1, 6, 2, 7])))]
    assert values[:5] == [5, 5, 6, 6, 7]


def test_parameters_are_validated():
    with pytest.raises(ValueError, match="ref_min_ftd"):
        Fjord(ref_min_ftd=0)


def test_real_fjord_is_b_at_every_horizon():
    cohort, reference = load_cohort(), load_reference()
    curve = Fjord().estimate(c_evidence(cohort, reference, "segment_fjord"))
    check_curve(curve)
    assert all(e.source == "reference" and "one market only" in e.reason and "B " in e.reason for e in curve)
    assert curve[-1].value == pytest.approx(147.19, abs=0.01)


def test_real_fjord_ab_mask_has_no_reference_so_it_is_baseline():
    reference = load_reference()
    fx = ab_mask_fixture(reference, "B", "segment_fjord", 60)
    ev = fx.known["segment_fjord"]
    assert [e.value for e in Fjord().estimate(ev)] == [e.value for e in Baseline().estimate(ev)]
