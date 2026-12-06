import pandas as pd
import pytest

from ltv.data import load_cohort, load_reference
from ltv.evidence import Evidence, Points, c_evidence
from ltv.horizons import HORIZONS
from ltv.strategies.baseline import Baseline
from ltv.strategies.borealis import Borealis, reference_factors, shape_distance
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
# C reliable for 6 horizons, but the mean falls below 0 after D30 (a plateau under the running max).
DROP_COUNTS, DROP_MEANS = [600] * 6, [1.0, 2.0, 3.0, 4.0, -3.0, -3.5]


def test_contract_17_horizons_and_every_none_has_a_reason():
    for ev in (_evidence(C_COUNTS, C_MEANS), _evidence([600, 600, 600, 100], [1.0, 2.0, 3.0, 9.0], _ref("A", [1, 2])),
               _evidence([400], [1.0])):
        curve = Borealis().estimate(ev)
        check_curve(curve)
        assert len(curve) == 17
        assert all(e.reason.strip() for e in curve if e.value is None)


def test_without_reference_it_is_baseline_and_says_so():
    ev = _evidence(C_COUNTS, C_MEANS)
    curve = Borealis().estimate(ev)
    assert [e.value for e in curve] == [e.value for e in Baseline().estimate(ev)]
    assert "no usable reference curve" in curve[4].reason and "kept by owner decision D1" in curve[4].reason


def test_reference_growth_is_borrowed_even_above_the_line():
    # A grows x2 per step from D30, much faster than Baseline's line: borealis does not cap it
    ref = _ref("A", [1, 2, 3, 4, 8, 16])
    curve = Borealis().estimate(_evidence(C_COUNTS, C_MEANS, ref))
    base = Baseline().estimate(_evidence(C_COUNTS, C_MEANS))
    check_curve(curve)
    assert curve[4].value == pytest.approx(8.0) and curve[5].value == pytest.approx(16.0)
    assert curve[4].value > base[4].value
    assert curve[4].source == "reference" and "A's observed growth" in curve[4].reason


def test_past_the_reference_baseline_line_is_kept_and_lifted():
    ref = _ref("A", [1, 2, 3, 4, 8])  # observed growth to D40 only
    curve = Borealis().estimate(_evidence(C_COUNTS, C_MEANS, ref))
    later = curve[5]
    assert later.source == "c_extrapolated" and "past A's last observed growth (D40)" in later.reason
    assert "kept by owner decision D1" in later.reason and "lifted by the running max" in later.reason
    assert later.value == pytest.approx(8.0)


def test_mean_below_zero_is_held_by_the_running_max_and_growth_starts_from_it():
    ref = _ref("A", [1, 2, 3, 4, 4.4, 4.84, 9.68])
    curve = Borealis().estimate(_evidence(DROP_COUNTS, DROP_MEANS, ref))
    assert [e.value for e in curve[:6]] == [1.0, 2.0, 3.0, 4.0, 4.0, 4.0]
    assert curve[6].value == pytest.approx(8.0)  # D50 value 4.0 x A's x2 at D60


def test_closest_market_is_borrowed():
    near = _ref("A", [1, 2, 3, 4, 4.2])  # C's own factors exactly, then slow
    far = _ref("B", [1, 1.1, 1.2, 1.3, 1.31])
    curve = Borealis().estimate(_evidence(C_COUNTS, C_MEANS, pd.concat([far, near])))
    assert curve[4].value == pytest.approx(4.2) and "A's" in curve[4].reason


def test_only_observed_reference_points_with_enough_ftds_count():
    extrapolated = _ref("A", [1, 2, 3, 4, 4.1], value_type="extrapolated")
    thin = _ref("B", [1, 2, 3, 4, 4.1], ftd=499)
    assert reference_factors(pd.concat([extrapolated, thin]), "s", 500) == {}
    assert reference_factors(_ref("A", [1, 2, 3, 4, 4.1], segment="other"), "s", 500) == {}


def test_shape_alone_when_baseline_has_no_line_then_unavailable_with_reason():
    ref = _ref("A", [1, 2, 3, 3.3])
    curve = Borealis().estimate(_evidence([600, 600, 600, 100], [1.0, 2.0, 3.0, 9.0], ref))
    check_curve(curve)
    assert curve[3].value == pytest.approx(3.3) and curve[3].source == "reference"
    assert all(e.value is None and e.source == "unavailable" and "no Baseline line" in e.reason for e in curve[4:])


def test_no_reliable_point_abstains_everywhere():
    curve = Borealis().estimate(_evidence([400], [1.0], _ref("A", [1, 2, 3])))
    assert all(e.value is None and e.reason for e in curve)


def test_curve_never_decreases():
    ref = _ref("A", [1, 2, 3, 4, 3.0, 3.5])  # reference dips below C's D30 value
    curve = Borealis().estimate(_evidence(C_COUNTS, C_MEANS, ref))
    values = [e.value for e in curve if e.value is not None]
    assert values == sorted(values)


def test_shape_distance():
    assert shape_distance({14: 2.0}, {14: 2.0}) == 0
    assert shape_distance({14: 2.0}, {20: 2.0}) == float("inf")


def test_parameters_are_validated():
    with pytest.raises(ValueError, match="ref_min_ftd"):
        Borealis(ref_min_ftd=0)


def test_real_borealis_borrows_a_to_d270_then_keeps_baseline_line():
    cohort, reference = load_cohort(), load_reference()
    ev = c_evidence(cohort, reference, "segment_borealis")
    curve, base = Borealis().estimate(ev), Baseline().estimate(ev)
    check_curve(curve)
    at = {e.horizon: e for e in curve}
    assert all(at[n].source == "observed" for n in HORIZONS[:10])  # D7..D150
    assert all(at[n].source == "reference" for n in (180, 210, 240, 270))
    assert "past A's last observed growth (D270)" in at[360].reason
    assert all(e.value >= b.value - 1e-9 for e, b in zip(curve, base))
