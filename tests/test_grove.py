import re

import pandas as pd
import pytest

from ltv.data import load_cohort, load_reference
from ltv.evidence import Evidence, Points, c_evidence
from ltv.horizons import HORIZONS
from ltv.strategies.baseline import Baseline
from ltv.strategies.grove import Grove, reference_gap, reference_levels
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
A = [3, 4, 5, 6, 7, 8, 9]


def test_contract_17_horizons_and_every_none_has_a_reason():
    for ev in (_evidence(C_COUNTS, C_MEANS), _evidence(C_COUNTS, C_MEANS, _ref("A", A)),
               _evidence([70], [2.0]), _evidence([70], [2.0], _ref("A", A, ftd=113)),
               _evidence([400] * 3, [1.0, 2.0, 3.0], pd.concat([_ref("A", A), _ref("B", A)]))):
        curve = Grove().estimate(ev)
        check_curve(curve)
        assert len(curve) == 17
        assert all(e.source and e.reason.strip() for e in curve)
        assert all(e.reason.strip() and e.source == "unavailable" for e in curve if e.value is None)


def test_thin_reference_is_never_borrowed_and_the_reason_names_it():
    curve = Grove().estimate(_evidence([70] * 3, [2.0, 3.0, 3.4], _ref("A", A, ftd=113)))
    assert all(e.value is None and e.source == "unavailable" for e in curve)
    assert "70 FTDs < min_ftd 500" in curve[0].reason
    assert "A 3.0000 on 113 FTDs < ref_min_ftd 500" in curve[0].reason
    assert "A has no value at D90" in curve[7].reason
    assert "no Baseline line (0 reliable points < min_points 4)" in curve[0].reason


def test_no_reference_curve_is_said():
    curve = Grove().estimate(_evidence([70], [2.0], _ref("A", A, segment="other")))
    assert all(e.value is None and "no reference curve for this segment" in e.reason for e in curve)
    assert all("no reference curve" in e.reason for e in Grove().estimate(_evidence([70], [2.0])))


def test_extrapolated_reference_is_named_and_not_borrowed():
    ref = _ref("A", A, value_type="extrapolated")
    assert reference_levels(ref, "s", 500) == {}
    assert reference_gap(ref, "s", 7, 500) == "no usable reference value (A is extrapolated at D7)"


def test_thin_c_points_are_never_used():
    low = Grove().estimate(_evidence([499] * 3, [-100.0, -100.0, -100.0], _ref("A", A)))
    high = Grove().estimate(_evidence([499] * 3, [100.0, 100.0, 100.0], _ref("A", A)))
    assert [e.value for e in low] == [e.value for e in high]


def test_usable_reference_is_borrowed_one_market_flagged_two_averaged():
    curve = Grove().estimate(_evidence([400], [1.0], _ref("A", A)))
    assert [e.value for e in curve[:7]] == pytest.approx(A)
    assert curve[0].source == "reference" and "one market only (not cross-checked): A 3.0000" in curve[0].reason
    curve = Grove().estimate(_evidence([400], [1.0], pd.concat([_ref("A", [1, 2]), _ref("B", A)])))
    assert curve[0].value == pytest.approx(2) and "mean of A 1.0000, B 3.0000" in curve[0].reason


def test_without_reference_it_is_baseline_and_says_so():
    ev = _evidence(C_COUNTS, C_MEANS)
    curve = Grove().estimate(ev)
    assert [e.value for e in curve] == [e.value for e in Baseline().estimate(ev)]
    assert curve[4].source == "c_extrapolated" and "kept by owner decision D1" in curve[4].reason


def test_reliable_c_points_are_kept_and_the_curve_never_decreases():
    curve = Grove().estimate(_evidence(C_COUNTS, C_MEANS, _ref("A", [1, 2, 3, 4, 3.5, 4.5, 7])))
    assert [e.source for e in curve[:4]] == ["observed"] * 4
    assert [e.value for e in curve[4:7]] == pytest.approx([4.0, 4.5, 7.0])
    assert "lifted by the running max to 4.0000" in curve[4].reason


def test_parameters_are_validated():
    with pytest.raises(ValueError, match="ref_min_ftd"):
        Grove(ref_min_ftd=0)


def test_real_grove_is_unavailable_at_every_horizon_with_what_is_missing():
    cohort, reference = load_cohort(), load_reference()
    curve = Grove().estimate(c_evidence(cohort, reference, "segment_grove"))
    check_curve(curve)
    assert all(e.value is None and e.source == "unavailable" for e in curve)
    assert all("< min_ftd 500" in e.reason and "no Baseline line" in e.reason for e in curve)
    by = {e.horizon: e.reason for e in curve}
    assert "70 FTDs < min_ftd 500" in by[7] and "A 4.8500 on 113 FTDs < ref_min_ftd 500" in by[7]
    assert "A 13.8700 on 38 FTDs < ref_min_ftd 500" in by[120]
    assert all("A has no value at D" in by[n] for n in HORIZONS if n >= 150)
    assert not any(re.search(r"\bB\b", r) for r in by.values())  # B has no grove
