import pandas as pd
import pytest

from ltv.data import load_cohort, load_reference
from ltv.evidence import Evidence, Points, c_evidence
from ltv.horizons import HORIZONS
from ltv.strategies.baseline import Baseline
from ltv.strategies.ember import Ember, reference_levels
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
A = [1, 2, 3, 4, 5, 6, 7]
B = [3, 4, 5, 6, 7, 8, 9]


def test_contract_17_horizons_and_every_none_has_a_reason():
    for ev in (_evidence(C_COUNTS, C_MEANS), _evidence(C_COUNTS, C_MEANS, _ref("A", A)),
               _evidence([400], [1.0]), _evidence([400], [1.0], _ref("A", A)),
               _evidence([400] * 3, [1.0, 2.0, 3.0], pd.concat([_ref("A", A), _ref("B", B)]))):
        curve = Ember().estimate(ev)
        check_curve(curve)
        assert len(curve) == 17
        assert all(e.reason.strip() for e in curve)
        assert all(e.reason.strip() and e.source == "unavailable" for e in curve if e.value is None)


def test_no_reliable_c_point_takes_the_mean_of_the_markets():
    ref = pd.concat([_ref("A", A), _ref("B", B)])
    curve = Ember().estimate(_evidence([400] * 3, [50.0, 60.0, 70.0], ref))
    assert [e.value for e in curve[:7]] == pytest.approx([2, 3, 4, 5, 6, 7, 8])
    assert all(e.source == "reference" for e in curve[:7])
    assert "mean of A 1.0000, B 3.0000" in curve[0].reason and "400 FTDs < min_ftd 500" in curve[0].reason


def test_thin_c_points_are_never_used():
    ref = pd.concat([_ref("A", A), _ref("B", B)])
    low = Ember().estimate(_evidence([499] * 3, [-100.0, -100.0, -100.0], ref))
    high = Ember().estimate(_evidence([499] * 3, [100.0, 100.0, 100.0], ref))
    assert [e.value for e in low] == [e.value for e in high]


def test_one_market_alone_where_the_other_has_no_value():
    ref = pd.concat([_ref("A", A), _ref("B", B[:5])])
    curve = Ember().estimate(_evidence([400], [1.0], ref))
    assert curve[5].value == pytest.approx(6) and "only A 6.0000" in curve[5].reason


def test_reliable_c_points_are_kept_and_the_level_never_falls_below_them():
    ref = _ref("A", [1, 2, 3, 4, 3.5, 4.5, 7])
    curve = Ember().estimate(_evidence(C_COUNTS, C_MEANS, ref))
    assert [e.source for e in curve[:4]] == ["observed"] * 4
    assert [e.value for e in curve[4:7]] == pytest.approx([4.0, 4.5, 7.0])
    assert curve[4].source == "reference" and "lifted by the running max to 4.0000" in curve[4].reason


def test_only_observed_reference_points_with_enough_ftds_count():
    extrapolated = _ref("A", A, value_type="extrapolated")
    thin = _ref("B", A, ftd=499)
    assert reference_levels(pd.concat([extrapolated, thin]), "s", 500) == {}
    assert reference_levels(_ref("A", A, segment="other"), "s", 500) == {}


def test_without_reference_it_is_baseline_and_says_so():
    ev = _evidence(C_COUNTS, C_MEANS)
    curve = Ember().estimate(ev)
    assert [e.value for e in curve] == [e.value for e in Baseline().estimate(ev)]
    assert curve[4].source == "c_extrapolated" and "kept by owner decision D1" in curve[4].reason


def test_past_the_reference_line_then_unavailable_with_reason():
    curve = Ember().estimate(_evidence(C_COUNTS, C_MEANS, _ref("A", A)))
    assert curve[7].source == "c_extrapolated" and "no observed reference value at D90" in curve[7].reason
    curve = Ember().estimate(_evidence([400], [1.0], _ref("A", A)))
    assert all(e.value is None and "no Baseline line" in e.reason for e in curve[7:])


def test_curve_never_decreases():
    ref = pd.concat([_ref("A", [5, 1, 6, 2, 7]), _ref("B", [0, 1, 0, 1, 0])])
    values = [e.value for e in Ember().estimate(_evidence([400], [1.0], ref)) if e.value is not None]
    assert values == sorted(values)


def test_parameters_are_validated():
    with pytest.raises(ValueError, match="ref_min_ftd"):
        Ember(ref_min_ftd=0)


def test_real_ember_is_the_mean_of_a_and_b_everywhere():
    cohort, reference = load_cohort(), load_reference()
    curve = Ember().estimate(c_evidence(cohort, reference, "segment_ember"))
    check_curve(curve)
    assert all(e.source == "reference" and "mean of A" in e.reason for e in curve)
    assert curve[-1].value == pytest.approx((23.15 + 31.38) / 2, abs=0.01)
