import pandas as pd
import pytest

from ltv.data import load_cohort, load_reference
from ltv.evidence import Evidence, Points, c_evidence
from ltv.horizons import HORIZONS
from ltv.strategies.baseline import Baseline
from ltv.strategies.cobalt import Cobalt, held_since, reference_factors, shape_distance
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
# C reliable for 6 horizons, but the mean falls below 0 after D30 (held by the running max).
DROP_COUNTS, DROP_MEANS = [600] * 6, [1.0, 2.0, 3.0, 4.0, -3.0, -3.5]


def test_contract_17_horizons_and_every_none_has_a_reason():
    for ev in (_evidence(C_COUNTS, C_MEANS), _evidence(DROP_COUNTS, DROP_MEANS, _ref("A", [1, 2])),
               _evidence([600, 600, 600, 100], [1.0, 2.0, 3.0, 9.0], _ref("A", [1, 2])),
               _evidence([400], [1.0])):
        curve = Cobalt().estimate(ev)
        check_curve(curve)
        assert len(curve) == 17
        assert all(e.reason.strip() for e in curve)
        assert all(e.reason.strip() and e.source == "unavailable" for e in curve if e.value is None)


def test_without_reference_it_is_baseline_and_says_so():
    ev = _evidence(C_COUNTS, C_MEANS)
    curve = Cobalt().estimate(ev)
    assert [e.value for e in curve] == [e.value for e in Baseline().estimate(ev)]
    assert "no usable reference curve" in curve[4].reason and "kept by owner decision D1" in curve[4].reason
    assert "not grown" not in curve[4].reason  # C is still rising at its last reliable point


def test_reference_growth_is_capped_by_baseline_line():
    # A grows x2 per step from D30, faster than Baseline's line: the line wins
    curve = Cobalt().estimate(_evidence(C_COUNTS, C_MEANS, _ref("A", [1, 2, 3, 4, 8, 16])))
    base = Baseline().estimate(_evidence(C_COUNTS, C_MEANS))
    assert curve[4].value == pytest.approx(base[4].value) and curve[4].source == "combined"
    assert "Baseline's line" in curve[4].reason and "below A's" not in curve[4].reason


def test_slower_reference_growth_is_borrowed_below_the_line():
    curve = Cobalt().estimate(_evidence(C_COUNTS, C_MEANS, _ref("A", [1, 2, 3, 4, 4.4, 4.84])))
    assert curve[4].value == pytest.approx(4.4) and curve[5].value == pytest.approx(4.84)
    assert curve[4].source == "combined" and "A's observed growth (4.4000), below Baseline's line" in curve[4].reason
    assert "past A's last observed growth (D50)" in curve[6].reason


def test_never_above_baseline():
    for ref in (None, _ref("A", [1, 2, 3, 4, 8, 16]), _ref("A", [1, 2, 3, 4, 4.4, 4.84])):
        for counts, means in ((C_COUNTS, C_MEANS), (DROP_COUNTS, DROP_MEANS)):
            curve = Cobalt().estimate(_evidence(counts, means, ref))
            base = Baseline().estimate(_evidence(counts, means, ref))
            assert all(c.value <= b.value + 1e-9 for c, b in zip(curve, base) if b.value is not None)


def test_held_curve_keeps_the_line_and_flags_it():
    ev = _evidence(DROP_COUNTS, DROP_MEANS)
    curve, base = Cobalt().estimate(ev), Baseline().estimate(ev)
    assert [e.value for e in curve[:6]] == [1.0, 2.0, 3.0, 4.0, 4.0, 4.0]
    assert [e.value for e in curve] == [e.value for e in base]
    later = curve[6]
    assert later.source == "c_extrapolated" and "kept by owner decision D1" in later.reason
    assert "not grown since D30" in later.reason and "D50 mean -3.5000 < held 4.0000" in later.reason


def test_held_since():
    assert held_since({7: 1.0, 14: 2.0}, {7: 1.0, 14: 2.0}) is None
    assert held_since({7: 1.0, 14: 3.0, 20: 2.0, 30: 0.0}, {7: 1.0, 14: 3.0, 20: 3.0, 30: 3.0}) == 14


def test_shape_alone_when_baseline_has_no_line_then_unavailable_with_reason():
    curve = Cobalt().estimate(_evidence([600, 600, 600, 100], [1.0, 2.0, 3.0, 9.0], _ref("A", [1, 2, 3, 3.3])))
    check_curve(curve)
    assert curve[3].value == pytest.approx(3.3) and curve[3].source == "reference"
    assert all(e.value is None and e.source == "unavailable" and "no Baseline line" in e.reason for e in curve[4:])


def test_no_reliable_point_abstains_everywhere():
    curve = Cobalt().estimate(_evidence([400], [1.0], _ref("A", [1, 2, 3])))
    assert all(e.value is None and e.reason for e in curve)


def test_curve_never_decreases():
    curve = Cobalt().estimate(_evidence(C_COUNTS, C_MEANS, _ref("A", [1, 2, 3, 4, 3.0, 3.5])))
    values = [e.value for e in curve if e.value is not None]
    assert values == sorted(values)


def test_only_observed_reference_points_with_enough_ftds_count():
    extrapolated = _ref("A", [1, 2, 3, 4, 4.1], value_type="extrapolated")
    thin = _ref("B", [1, 2, 3, 4, 4.1], ftd=499)
    assert reference_factors(pd.concat([extrapolated, thin]), "s", 500) == {}
    assert reference_factors(_ref("A", [1, 2, 3, 4, 4.1], segment="other"), "s", 500) == {}


def test_shape_distance():
    assert shape_distance({14: 2.0}, {14: 2.0}) == 0
    assert shape_distance({14: 2.0}, {20: 2.0}) == float("inf")


def test_parameters_are_validated():
    with pytest.raises(ValueError, match="ref_min_ftd"):
        Cobalt(ref_min_ftd=0)


def test_real_cobalt_is_baseline_today_with_flagged_reasons():
    cohort, reference = load_cohort(), load_reference()
    ev = c_evidence(cohort, reference, "segment_cobalt")
    curve, base = Cobalt().estimate(ev), Baseline().estimate(ev)
    check_curve(curve)
    at = {e.horizon: e for e in curve}
    assert all(at[n].source == "observed" for n in HORIZONS[:10])  # D7..D150
    assert [e.value for e in curve] == [e.value for e in base]
    assert all(at[n].source == "c_extrapolated" for n in HORIZONS[10:])
    assert "A has no observed growth from D150" in at[360].reason
    assert "not grown since D60" in at[360].reason
