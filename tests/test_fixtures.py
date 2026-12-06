import pandas as pd
import pytest
from stubs import cohort_of, reference_curve

from ltv.data import CohortError, load_cohort, load_reference
from ltv.evidence import Points, cohort_points
from ltv.fixtures import FixtureError, ab_mask_fixture, ab_mask_fixtures, backtest_fixture
from ltv.horizons import HORIZONS

# --- C backtest -------------------------------------------------------------

# user_id, segment, days_observed, base: vtd_dN = base + N when observed
USERS = [
    ("u1", "a", 100, 1.0),
    ("u2", "a", 100, 3.0),
    ("u3", "a", 40, 0.0),  # 10 days after a 30-day shift: masked from D14
    ("u4", "a", 10, 5.0),  # below 0 after the shift: dropped
    ("u6", "a", 95, 2.0),
    ("u5", "b", 5, 0.0),  # dropped: segment b is empty after the shift
]
TINY_REFERENCE = reference_curve("A", "a", ["observed"] * 17, [1000] * 17)


def _counts(points):
    return dict(zip(HORIZONS, points.ftd_count))


def test_two_tests__b3_backtest_sees_the_shifted_cohort():
    fixture = backtest_fixture(cohort_of(USERS), TINY_REFERENCE, k=30, hidden_below=2, truth_min_ftd=2)

    assert fixture.kind == "backtest"
    assert fixture.id == "backtest_k30"
    assert set(fixture.known) == {"a", "b"}
    a = fixture.known["a"]
    assert a.segment == "a"
    # shifted days: u1 70, u2 70, u3 10, u6 65; u4 and u5 dropped
    shifted = cohort_of([("u1", "a", 70, 1.0), ("u2", "a", 70, 3.0), ("u3", "a", 10, 0.0), ("u6", "a", 65, 2.0)])
    assert a.target == cohort_points(shifted, "a")
    assert _counts(a.target)[7] == 4 and _counts(a.target)[14] == 3 and _counts(a.target)[90] == 0
    assert fixture.known["b"].target == Points((0,) * 17, (None,) * 17)
    pd.testing.assert_frame_equal(a.reference, TINY_REFERENCE)


def test_two_tests__b3_backtest_truth_is_today_where_hidden_before_the_shift():
    fixture = backtest_fixture(cohort_of(USERS), TINY_REFERENCE, k=30, hidden_below=2, truth_min_ftd=2)

    # today seg a: 90 has u1, u2, u6 (3 >= 2); shifted: 0 at 90 (< 2). 60 and below
    # had >= 2 before the shift, 120 has 0 today.
    assert dict(fixture.truth) == {("a", 90): (pytest.approx((91.0 + 93.0 + 92.0) / 3), 3)}
    with pytest.raises(TypeError):
        fixture.truth[("a", 7)] = (0.0, 0)


def test_same_user__s3_backtest_prior_mean_comes_from_the_shifted_cohort_only():
    fixture = backtest_fixture(cohort_of(USERS), TINY_REFERENCE, k=30, hidden_below=2, truth_min_ftd=2)
    shifted = cohort_of([("u1", "a", 70, 1.0), ("u2", "a", 70, 3.0), ("u3", "a", 10, 0.0), ("u6", "a", 65, 2.0)])
    prior = dict(zip(HORIZONS, fixture.known["a"].target.prior_mean))

    assert fixture.known["a"].target.prior_mean == cohort_points(shifted, "a").prior_mean
    # D90 is matured by u1, u2, u6 today but by nobody before the shift
    assert prior[60] == pytest.approx((51.0 + 53.0 + 52.0) / 3)
    assert prior[90] is None
    assert cohort_points(cohort_of(USERS), "a").prior_mean[HORIZONS.index(90)] is not None
    assert dict(fixture.truth) == {("a", 90): (pytest.approx((91.0 + 93.0 + 92.0) / 3), 3)}


def test_two_tests__b3_backtest_does_not_change_or_follow_its_inputs():
    cohort, reference = cohort_of(USERS), TINY_REFERENCE.copy()
    fixture = backtest_fixture(cohort, reference, k=30, hidden_below=2, truth_min_ftd=2)
    pd.testing.assert_frame_equal(cohort, cohort_of(USERS))

    reference.loc[0, "vtd"] = -999.0
    pd.testing.assert_frame_equal(fixture.known["a"].reference, TINY_REFERENCE)


def test_two_tests__b3_backtest_rejects_a_bad_cohort_or_k():
    bad = cohort_of(USERS)
    bad.loc[bad["user_id"] == "u3", "vtd_d60"] = 1.0  # immature cell with a value
    with pytest.raises(CohortError):
        backtest_fixture(bad, TINY_REFERENCE, k=30)
    for k in (0, -1, 1.5, True):
        with pytest.raises(ValueError, match="k"):
            backtest_fixture(cohort_of(USERS), TINY_REFERENCE, k=k)


def test_two_tests__b3_hidden_and_truth_thresholds_are_separate():
    # three users reach D90 today, one of them D120; 60 days ago they were at 30 and 60
    users = [("p", "a", 90, 0.0), ("q", "a", 90, 1.0), ("r", "a", 120, 2.0)]

    strict = backtest_fixture(cohort_of(users), TINY_REFERENCE, k=60, hidden_below=3, truth_min_ftd=3)
    loose = backtest_fixture(cohort_of(users), TINY_REFERENCE, k=60, hidden_below=3, truth_min_ftd=1)

    # before the shift: 3 users at D7..D30, 1 user at D40..D60 -> hidden from D40
    assert sorted(n for _, n in strict.truth) == [40, 50, 60, 90]
    assert sorted(n for _, n in loose.truth) == [40, 50, 60, 90, 120]
    assert loose.truth[("a", 120)] == (pytest.approx(122.0), 1)


def test_two_tests__b3_backtest_defaults_hide_below_500_and_keep_every_truth():
    fixture = backtest_fixture(load_cohort(), load_reference(), k=60)
    segments = {segment for segment, _ in fixture.truth}
    # every segment has truth now, including those that never reach 500 FTDs
    assert {"segment_ember", "segment_fjord"} <= segments
    for (segment, n), (_, truth_n) in fixture.truth.items():
        assert truth_n >= 1
        assert _counts(fixture.known[segment].target)[n] < 500

    strict = backtest_fixture(load_cohort(), load_reference(), k=60, truth_min_ftd=500)
    assert {s for s, _ in strict.truth} <= {"segment_aurora", "segment_borealis", "segment_cobalt", "segment_dune"}


# --- A/B mask ---------------------------------------------------------------

# A/x: observed with 1000 FTDs to D150, observed with 400 to D270, then extrapolated.
A_X = reference_curve("A", "x", ["observed"] * 14 + ["extrapolated"] * 3, [1000] * 10 + [400] * 4 + [100] * 3)
B_X = reference_curve("B", "x", ["observed"] * 17, [1000] * 17, values=[2.0 * n for n in HORIZONS])
A_Y = reference_curve("A", "y", ["observed"] * 5 + [None] * 12, [10] * 5 + [None] * 12)
REFERENCE = pd.concat([A_X, B_X, A_Y], ignore_index=True)


def test_two_tests__b4_ab_mask_keeps_the_prefix_and_hides_the_rest():
    fixture = ab_mask_fixture(REFERENCE, "A", "x", last_known=60)

    assert fixture.kind == "ab_mask"
    assert fixture.id == "ab_mask_A_x_d60"
    assert set(fixture.known) == {"x"}
    target = fixture.known["x"].target
    assert target.ftd_count == (1000,) * 7 + (0,) * 10
    assert target.mean == tuple(float(n) for n in HORIZONS[:7]) + (None,) * 10


def test_same_user__s4_ab_mask_has_no_prior_mean():
    target = ab_mask_fixture(REFERENCE, "A", "x", last_known=60).known["x"].target
    assert target.prior_mean == (None,) * 17


def test_two_tests__b4_ab_mask_reference_holds_no_part_of_the_target():
    reference = ab_mask_fixture(REFERENCE, "A", "x", last_known=60).known["x"].reference
    assert not ((reference.market == "A") & (reference.segment == "x")).any()
    pd.testing.assert_frame_equal(
        reference.reset_index(drop=True), pd.concat([B_X, A_Y], ignore_index=True)
    )


def test_two_tests__b4_ab_mask_truth_is_hidden_observed_points_at_500_or_more():
    fixture = ab_mask_fixture(REFERENCE, "A", "x", last_known=60)
    # 90..150 are observed at 1000; 180..270 are observed at 400; 300+ are extrapolated
    assert dict(fixture.truth) == {("x", n): (float(n), 1000) for n in (90, 120, 150)}


@pytest.mark.parametrize(
    "market, segment, last_known, problem",
    [
        ("A", "x", 300, "extrapolated"),  # the kept part would include Baseline's output
        ("A", "x", 150, "no truth"),  # nothing hidden is observed at >= 500
        ("A", "y", 60, "no value"),  # a kept horizon has no value
        ("A", "x", 61, "horizon"),
        ("C", "x", 60, "no curve"),
    ],
)
def test_two_tests__b4_ab_mask_rejects_fixtures_it_cannot_build(market, segment, last_known, problem):
    with pytest.raises(FixtureError, match=problem):
        ab_mask_fixture(REFERENCE, market, segment, last_known)


def test_two_tests__b5_ab_mask_fixtures_builds_every_valid_combination():
    fixtures = ab_mask_fixtures(REFERENCE, last_known_options=(60, 150))
    assert [f.id for f in fixtures] == ["ab_mask_A_x_d60", "ab_mask_B_x_d60", "ab_mask_B_x_d150"]


def test_two_tests__b5_ab_mask_on_real_reference_uses_only_observed_truth():
    reference = load_reference()
    fixtures = ab_mask_fixtures(reference, last_known_options=(30, 60, 90, 120, 180))
    assert len(fixtures) > 0
    rows = reference.set_index(["market", "segment", "horizon_days"])
    for fixture in fixtures:
        market, rest = fixture.id.removeprefix("ab_mask_").split("_", 1)  # ab_mask_A_segment_dune_d90
        segment = rest.rsplit("_d", 1)[0]
        for (seg, n), (value, count) in fixture.truth.items():
            row = rows.loc[(market, seg, n)]
            assert row.value_type == "observed" and row.ftd_count >= 500
            assert (value, count) == (row.vtd, row.ftd_count)
        ref = fixture.known[segment].reference
        assert not ((ref.market == market) & (ref.segment == segment)).any()
