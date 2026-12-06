import re

import pandas as pd
import pytest

from ltv.data import load_cohort, load_reference
from ltv.evidence import Evidence, Points, c_evidence
from ltv.fixtures import ab_mask_fixture
from ltv.horizons import HORIZONS
from ltv.strategies.baseline import Baseline
from ltv.strategies.harbor import Harbor, reference_gap, reference_levels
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
A_THIN = [13, 47, 56, 56, 56, 72, 72, 310]  # A on 154 FTDs: never borrowed


def test_contract_17_horizons_and_every_none_has_a_reason():
    for ev in (_evidence(C_COUNTS, C_MEANS), _evidence(C_COUNTS, C_MEANS, _ref("B", B)),
               _evidence([19], [-18.0]), _evidence([19], [-18.0], _ref("B", B)),
               _evidence([19], [-18.0], pd.concat([_ref("A", B, ftd=154), _ref("B", B)])),
               _evidence([400] * 3, [1.0, 2.0, 3.0], pd.concat([_ref("A", B), _ref("B", B)]))):
        curve = Harbor().estimate(ev)
        check_curve(curve)
        assert len(curve) == 17
        assert all(e.source and e.reason.strip() for e in curve)
        assert all(e.reason.strip() and e.source == "unavailable" for e in curve if e.value is None)


def test_no_reliable_c_point_takes_the_one_market_and_says_so():
    curve = Harbor().estimate(_evidence([19] * 3, [-18.0, -9.0, -7.0], _ref("B", B)))
    assert [e.value for e in curve[:7]] == pytest.approx(B)
    assert all(e.source == "reference" for e in curve[:7])
    assert "one market only (not cross-checked): B 3.0000" in curve[0].reason
    assert "19 FTDs < min_ftd 500" in curve[0].reason


def test_thin_c_points_are_never_used_whatever_their_sign():
    low = Harbor().estimate(_evidence([499] * 3, [-100.0, -100.0, -100.0], _ref("B", B)))
    high = Harbor().estimate(_evidence([499] * 3, [100.0, 100.0, 100.0], _ref("B", B)))
    assert [e.value for e in low] == [e.value for e in high]


def test_thin_reference_is_never_borrowed_and_the_reason_names_it():
    curve = Harbor().estimate(_evidence([19] * 3, [-18.0, -9.0, -7.0], pd.concat([_ref("A", A_THIN, ftd=154), _ref("B", B)])))
    assert [e.value for e in curve[:7]] == pytest.approx(B)  # A's thin level is not averaged in
    assert "A " not in curve[0].reason
    assert "A 310.0000 on 154 FTDs < ref_min_ftd 500" in curve[7].reason
    assert "B has no value at D90" in curve[7].reason
    assert curve[7].value is None and "no Baseline line (0 reliable points < min_points 4)" in curve[7].reason


def test_extrapolated_reference_is_named_and_not_borrowed():
    ref = _ref("B", B, value_type="extrapolated")
    assert reference_levels(ref, "s", 500) == {}
    assert reference_gap(ref, "s", 7, 500) == "no usable reference value (B is extrapolated at D7)"
    assert reference_gap(_ref("B", B, segment="other"), "s", 7, 500) == "no reference curve for this segment"


def test_two_markets_take_the_mean():
    curve = Harbor().estimate(_evidence([19], [1.0], pd.concat([_ref("A", [1, 2]), _ref("B", B)])))
    assert curve[0].value == pytest.approx(2) and "mean of A 1.0000, B 3.0000" in curve[0].reason


def test_without_reference_it_is_baseline_and_says_so():
    ev = _evidence(C_COUNTS, C_MEANS)
    curve = Harbor().estimate(ev)
    assert [e.value for e in curve] == [e.value for e in Baseline().estimate(ev)]
    assert curve[4].source == "c_extrapolated" and "kept by owner decision D1" in curve[4].reason


def test_reliable_c_points_are_kept_and_the_curve_never_decreases():
    curve = Harbor().estimate(_evidence(C_COUNTS, C_MEANS, _ref("B", [1, 2, 3, 4, 3.5, 4.5, 7])))
    assert [e.source for e in curve[:4]] == ["observed"] * 4
    assert [e.value for e in curve[4:7]] == pytest.approx([4.0, 4.5, 7.0])
    assert "lifted by the running max to 4.0000" in curve[4].reason


def test_parameters_are_validated():
    with pytest.raises(ValueError, match="ref_min_ftd"):
        Harbor(ref_min_ftd=0)


def test_real_harbor_is_b_to_d270_then_unavailable_with_what_is_missing():
    cohort, reference = load_cohort(), load_reference()
    curve = Harbor().estimate(c_evidence(cohort, reference, "segment_harbor"))
    check_curve(curve)
    by = {e.horizon: e for e in curve}
    early = [n for n in HORIZONS if n <= 270]
    assert all(by[n].source == "reference" and "one market only (not cross-checked): B " in by[n].reason for n in early)
    assert not any(re.search(r"\bA \d", by[n].reason) for n in early)  # A's harbor is never on 500 FTDs
    assert by[7].value == pytest.approx(12.19) and by[270].value == pytest.approx(93.97)
    for n, a_ftd in ((300, 43), (330, 35), (360, 30)):
        assert by[n].value is None and by[n].source == "unavailable"
        assert f"B is extrapolated at D{n}" in by[n].reason
        assert f"A 310.0800 on {a_ftd} FTDs < ref_min_ftd 500" in by[n].reason
        assert "no Baseline line (0 reliable points < min_points 4)" in by[n].reason


def test_real_harbor_ab_mask_has_no_usable_reference_so_it_is_baseline():
    reference = load_reference()
    fx = ab_mask_fixture(reference, "B", "segment_harbor", 60)
    ev = fx.known["segment_harbor"]
    assert [e.value for e in Harbor().estimate(ev)] == [e.value for e in Baseline().estimate(ev)]
