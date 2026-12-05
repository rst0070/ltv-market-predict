import re
from statistics import linear_regression

import pandas as pd

from ltv.data import check_cohort, load_cohort, load_reference
from ltv.evidence import Evidence
from ltv.horizons import HORIZONS, vtd_col
from ltv.strategies.baseline import Baseline
from ltv.strategy import check_curve

# Published A/B reference points (markets_ab_reference_curves.parquet).
A_COBALT_OBSERVED = [2.43, 3.42, 4.19, 4.81, 6.56, 6.84, 7.56]  # D7..D60
A_COBALT_EXTRAPOLATED = [10.79, 13.71, 16.63, 19.54, 22.46, 25.37, 28.29, 31.21, 34.12, 37.04]  # D90..D360
A_AURORA_OBSERVED = [1.37, 2.22, 2.87, 4.04, 5.28, 5.96, 6.62, 9.10, 11.04, 12.82, 13.19, 18.65, 25.46]  # D7..D240
A_AURORA_EXTRAPOLATED = [25.46, 27.05, 29.65, 32.24]  # D270..D360


def _users(segment, count, days_observed, values, start=0):
    """`count` identical users of `segment` observed for `days_observed` days.
    values[i] is vtd at HORIZONS[i]; horizons past days_observed are NA."""
    rows = []
    for i in range(count):
        row = {"user_id": f"{segment}-{start + i}", "segment": segment, "days_observed": days_observed}
        for j, n in enumerate(HORIZONS):
            row[vtd_col(n)] = float(values[j]) if n <= days_observed and j < len(values) else float("nan")
        rows.append(row)
    return rows


def _cohort(*groups):
    rows = [r for g in groups for r in g]
    frame = pd.DataFrame(rows)
    frame["days_observed"] = frame["days_observed"].astype("int64")
    for n in HORIZONS:
        frame[vtd_col(n)] = frame[vtd_col(n)].astype("float64")
    check_cohort(frame)
    return frame


def _reference():
    return pd.DataFrame(
        {
            "market": ["A", "A"],
            "segment": ["segment_x", "segment_x"],
            "horizon_days": [7, 14],
            "ftd_count": [1000, 1000],
            "vtd": [1.0, 2.0],
            "value_type": ["observed", "observed"],
        }
    )


def _estimate(cohort, segment="s", strategy=None):
    curve = (strategy or Baseline()).estimate(Evidence(cohort, _reference()), segment)
    check_curve(curve)
    return curve


def _close(a, b, tol=0.01):
    return a is not None and abs(a - b) <= tol + 1e-9


def test_baseline__ac_1_reliable_means_at_least_min_ftd_users():
    values = [0.1 * n for n in HORIZONS]
    cohort = _cohort(_users("s", 500, 60, values), _users("s", 499, 360, values, start=500))

    curve = {e.horizon: e for e in _estimate(cohort)}
    for n in (7, 14, 20, 30, 40, 50, 60):
        assert curve[n].source == "observed"
    assert curve[90].source != "observed"

    curve = {e.horizon: e for e in _estimate(cohort, strategy=Baseline(min_ftd=499))}
    assert curve[90].source == "observed"


def test_baseline__ac_2_observed_values_are_running_max_of_reliable_means():
    curve = _estimate(_cohort(_users("s", 500, 30, [2.0, 1.0, 3.0, -1.0])))
    assert [e.source for e in curve[:4]] == ["observed"] * 4
    assert [e.value for e in curve[:4]] == [2.0, 2.0, 3.0, 3.0]

    curve = _estimate(_cohort(_users("s", 500, 14, [-5.0, -6.0])))
    assert [e.source for e in curve[:2]] == ["observed"] * 2
    assert [e.value for e in curve[:2]] == [-5.0, -5.0]


def test_baseline__ac_3_unreliable_horizons_get_floored_ols_trend_then_running_max():
    means = [1.0, 3.0, 2.0, 4.0, 5.0, 6.0]  # D7..D50
    adj = [1.0, 3.0, 3.0, 4.0, 5.0, 6.0]
    xs = list(HORIZONS[:6])
    slope, intercept = linear_regression(xs, adj)
    running, expected = adj[-1], {}
    for n in HORIZONS[6:]:
        running = max(running, max(0.0, intercept + slope * n))
        expected[n] = running

    curve = {e.horizon: e for e in _estimate(_cohort(_users("s", 500, 50, means)))}
    for n in HORIZONS[:6]:
        assert curve[n].source == "observed"
    for n in HORIZONS[6:]:
        assert curve[n].source == "c_extrapolated"
        assert abs(curve[n].value - expected[n]) < 1e-9

    curve = _estimate(_cohort(_users("s", 500, 50, [-1.0] * 6)))
    assert [e.source for e in curve[6:]] == ["c_extrapolated"] * 11
    assert [e.value for e in curve[6:]] == [0.0] * 11


def test_baseline__ac_4_too_few_reliable_points_abstains_after_them():
    values = [1.0, 2.0, 3.0] + [4.0] * 14
    cohort = _cohort(_users("s", 500, 20, values), _users("s", 7, 360, values, start=500))
    curve = _estimate(cohort)
    assert [e.source for e in curve[:3]] == ["observed"] * 3
    assert [e.value for e in curve[:3]] == [1.0, 2.0, 3.0]
    for e in curve[3:]:
        assert e.source == "unavailable"
        names_points = re.search(r"\b3\b", e.reason) and re.search(r"\b4\b", e.reason)
        names_ftd = re.search(r"\b7\b", e.reason) and re.search(r"\b500\b", e.reason)
        assert names_points or names_ftd

    evidence = Evidence(load_cohort(), load_reference())
    for segment in ("segment_ember", "segment_fjord", "segment_grove", "segment_harbor"):
        curve = Baseline().estimate(evidence, segment)
        check_curve(curve)
        assert [e.source for e in curve] == ["unavailable"] * 17


def test_baseline__ac_5_segment_without_users_is_fully_unavailable():
    cohort = _cohort(_users("s", 500, 360, [1.0] * 17))
    curve = _estimate(cohort, segment="segment_nobody")
    assert [e.source for e in curve] == ["unavailable"] * 17
    for e in curve:
        assert "no users" in e.reason.lower()


def test_baseline__ac_6_reads_only_its_segment_and_never_changes_evidence():
    a_values = [1.0, 3.0, 2.0, 4.0, 5.0, 6.0, 7.0, 8.0]
    cohort = _cohort(_users("a", 500, 90, a_values), _users("b", 600, 360, [9.0] * 17))
    evidence = Evidence(cohort, _reference())
    cohort_before, reference_before = cohort.copy(), evidence.reference.copy()

    first = Baseline().estimate(evidence, "a")
    pd.testing.assert_frame_equal(evidence.cohort, cohort_before)
    pd.testing.assert_frame_equal(evidence.reference, reference_before)
    second = Baseline().estimate(evidence, "a")
    pd.testing.assert_frame_equal(evidence.cohort, cohort_before)
    pd.testing.assert_frame_equal(evidence.reference, reference_before)
    assert first == second
    assert first[0].source == "observed" and first[0].value == 1.0
    assert first[2].value == 3.0

    changed_cohort = _cohort(_users("a", 500, 90, a_values), _users("b", 50, 30, [-4.0] * 17))
    changed_reference = _reference().assign(vtd=[100.0, 200.0])
    assert Baseline().estimate(Evidence(changed_cohort, changed_reference), "a") == first

    for segment in ("a", "b"):
        check_curve(Baseline().estimate(evidence, segment))
        check_curve(Baseline().estimate(Evidence(changed_cohort, changed_reference), segment))


def test_baseline__ac_7_reproduces_published_ab_extrapolations():
    cohort = _cohort(_users("s", 500, 60, A_COBALT_OBSERVED))
    curve = _estimate(cohort)
    for e, published in zip(curve[7:], A_COBALT_EXTRAPOLATED, strict=True):
        assert e.source == "c_extrapolated"
        assert _close(e.value, published)

    cohort = _cohort(_users("s", 500, 240, A_AURORA_OBSERVED))
    curve = _estimate(cohort)
    for e, published in zip(curve[13:], A_AURORA_EXTRAPOLATED, strict=True):
        assert e.source == "c_extrapolated"
        assert _close(e.value, published)


def test_baseline__ac_8_real_market_c_fitted_segments():
    evidence = Evidence(load_cohort(), load_reference())
    expected_d360 = {
        "segment_aurora": 74.41,
        "segment_borealis": 7.11,
        "segment_cobalt": 26.43,
        "segment_dune": 58.09,
    }
    for segment, d360 in expected_d360.items():
        curve = Baseline().estimate(evidence, segment)
        check_curve(curve)
        assert curve[-1].source == "c_extrapolated"
        assert _close(curve[-1].value, d360)

    aurora = {e.horizon: e for e in Baseline().estimate(evidence, "segment_aurora")}
    for n in (210, 240, 270, 300, 330, 360):
        assert aurora[n].source == "c_extrapolated"


def _raises_value_error(make):
    try:
        make()
    except ValueError:
        return True
    return False


def test_baseline__ac_9_thresholds_must_be_positive_ints():
    assert _raises_value_error(lambda: Baseline(min_ftd=0))
    assert _raises_value_error(lambda: Baseline(min_points=0))
    assert _raises_value_error(lambda: Baseline(min_ftd=500.0))
    assert _raises_value_error(lambda: Baseline(min_points="4"))
    assert not _raises_value_error(lambda: Baseline(min_ftd=1, min_points=1))
