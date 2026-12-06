import pandas as pd
import pytest

from ltv.data import load_cohort, load_reference
from ltv.evidence import Evidence, Points, c_evidence
from ltv.horizons import HORIZONS
from ltv.strategies.baseline import Baseline
from ltv.strategies.dune import Dune, own_factors, reference_factors, shape_distance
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
# A plateaus after D30 (x1.1 then flat); B keeps growing x2 per step.
PLATEAU = [1, 2, 3, 4, 4.4, 4.4, 4.4]
GROWTH = [1, 2.5, 4, 5, 10, 20, 40]


def test_contract_17_horizons_and_every_none_has_a_reason():
    for ev in (_evidence(C_COUNTS, C_MEANS), _evidence(C_COUNTS, C_MEANS, _ref("A", PLATEAU)),
               _evidence([600, 600, 600, 100], [1.0, 2.0, 3.0, 9.0], _ref("A", [1, 2, 3, 3.3])),
               _evidence([400], [1.0], _ref("A", PLATEAU))):
        curve = Dune().estimate(ev)
        check_curve(curve)
        assert len(curve) == 17
        assert all(e.reason.strip() for e in curve)
        assert all(e.reason.strip() and e.source == "unavailable" for e in curve if e.value is None)


def test_without_reference_it_is_baseline_and_says_so():
    ev = _evidence(C_COUNTS, C_MEANS)
    curve = Dune().estimate(ev)
    assert [e.value for e in curve] == [e.value for e in Baseline().estimate(ev)]
    assert "no usable reference curve" in curve[4].reason and "kept by owner decision D1" in curve[4].reason


def test_slower_reference_growth_is_borrowed_below_the_line():
    curve = Dune().estimate(_evidence(C_COUNTS, C_MEANS, _ref("A", PLATEAU)))
    assert [e.value for e in curve[4:7]] == pytest.approx([4.4, 4.4, 4.4])
    assert curve[4].source == "combined" and "A's observed growth (4.4000), below Baseline's line" in curve[4].reason
    assert "past A's last observed growth (D60)" in curve[7].reason and "kept by owner decision D1" in curve[7].reason


def test_faster_reference_growth_is_capped_by_the_line():
    curve = Dune().estimate(_evidence(C_COUNTS, C_MEANS, _ref("A", [1, 2, 3, 4, 8, 16])))
    base = Baseline().estimate(_evidence(C_COUNTS, C_MEANS))
    assert curve[4].value == pytest.approx(base[4].value) and curve[4].source == "combined"
    assert "Baseline's line" in curve[4].reason and "below D30 value x A's observed growth (8.0000)" in curve[4].reason


def test_closest_market_is_borrowed():
    # C's steps (x2, x1.5, x1.33) match A exactly; B's differ
    ref = pd.concat([_ref("A", PLATEAU), _ref("B", GROWTH)])
    curve = Dune().estimate(_evidence(C_COUNTS, C_MEANS, ref))
    assert "A's observed growth" in curve[4].reason and curve[4].value == pytest.approx(4.4)


def test_never_above_baseline():
    for ref in (None, _ref("A", PLATEAU), _ref("B", GROWTH), pd.concat([_ref("A", PLATEAU), _ref("B", GROWTH)])):
        ev = _evidence(C_COUNTS, C_MEANS, ref)
        curve, base = Dune().estimate(ev), Baseline().estimate(ev)
        assert all(c.value <= b.value + 1e-9 for c, b in zip(curve, base) if b.value is not None)


def test_only_observed_reference_points_with_enough_ftds_count():
    extrapolated = _ref("A", PLATEAU, value_type="extrapolated")
    thin = _ref("B", PLATEAU, ftd=499)
    assert reference_factors(pd.concat([extrapolated, thin]), "s", 500) == {}
    assert reference_factors(_ref("A", PLATEAU, segment="other"), "s", 500) == {}


def test_shape_alone_when_baseline_has_no_line_then_unavailable_with_reason():
    curve = Dune().estimate(_evidence([600, 600, 600, 100], [1.0, 2.0, 3.0, 9.0], _ref("A", [1, 2, 3, 3.3])))
    check_curve(curve)
    assert curve[3].value == pytest.approx(3.3) and curve[3].source == "reference"
    assert all(e.value is None and e.source == "unavailable" and "no Baseline line" in e.reason for e in curve[4:])


def test_no_reliable_point_abstains_everywhere():
    curve = Dune().estimate(_evidence([400], [1.0], _ref("A", PLATEAU)))
    assert all(e.value is None and e.reason for e in curve)


def test_curve_never_decreases():
    curve = Dune().estimate(_evidence(C_COUNTS, C_MEANS, _ref("A", [1, 2, 3, 4, 3.0, 3.5])))
    values = [e.value for e in curve if e.value is not None]
    assert values == sorted(values)


def test_helpers():
    assert own_factors({7: 1.0, 14: 2.0, 30: 3.0}) == {14: 2.0}
    assert shape_distance({14: 2.0}, {14: 2.0}) == 0
    assert shape_distance({14: 2.0}, {20: 2.0}) == float("inf")


def test_parameters_are_validated():
    with pytest.raises(ValueError, match="ref_min_ftd"):
        Dune(ref_min_ftd=0)


def test_real_dune_borrows_a_to_d360_and_stays_at_or_below_baseline():
    cohort, reference = load_cohort(), load_reference()
    ev = c_evidence(cohort, reference, "segment_dune")
    curve, base = Dune().estimate(ev), Baseline().estimate(ev)
    check_curve(curve)
    at = {e.horizon: e for e in curve}
    assert all(at[n].source == "observed" for n in HORIZONS[:12])  # D7..D210
    assert all(at[n].source == "combined" and "A's observed growth" in at[n].reason for n in HORIZONS[12:])
    assert all(c.value <= b.value + 1e-9 for c, b in zip(curve, base))
    assert at[360].value < base[-1].value
    assert at[360].value == pytest.approx(45.0, abs=0.1)
