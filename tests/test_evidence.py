import pandas as pd
import pytest

from ltv.evidence import Points, PointsError, cohort_points
from ltv.horizons import HORIZONS, vtd_col

ZEROS = (0,) * len(HORIZONS)
NONES = (None,) * len(HORIZONS)


def _cohort(users):
    """users: (user_id, segment, days_observed, base); vtd_dN = base + N when observed."""
    rows = []
    for user_id, segment, days, base in users:
        row = {"user_id": user_id, "segment": segment, "days_observed": days}
        row.update({vtd_col(n): (base + n if days >= n else float("nan")) for n in HORIZONS})
        rows.append(row)
    return pd.DataFrame(rows)


def test_two_tests__b1_points_accepts_counts_with_means():
    counts = (10,) * 3 + (0,) * 14
    means = (1, 2.5, -3.0) + (None,) * 14
    points = Points(counts, means)
    assert points.ftd_count == counts
    assert points.mean == (1.0, 2.5, -3.0) + (None,) * 14
    assert all(type(m) is float for m in points.mean[:3])
    Points(ZEROS, NONES)


@pytest.mark.parametrize(
    "counts, means",
    [
        (ZEROS[:-1], NONES[:-1]),  # 16 horizons
        ((1,) + ZEROS[1:], NONES),  # count 1 without a mean
        (ZEROS, (1.0,) + NONES[1:]),  # a mean with count 0
        ((-1,) + ZEROS[1:], NONES),  # negative count
        ((1.5,) + ZEROS[1:], (1.0,) + NONES[1:]),  # non-int count
        ((True,) + ZEROS[1:], (1.0,) + NONES[1:]),  # bool count
        ((1,) + ZEROS[1:], (float("nan"),) + NONES[1:]),
        ((1,) + ZEROS[1:], (float("inf"),) + NONES[1:]),
        ((1,) + ZEROS[1:], ("1",) + NONES[1:]),
    ],
)
def test_two_tests__b1_points_rejects_malformed_input(counts, means):
    with pytest.raises(PointsError):
        Points(counts, means)


def test_two_tests__b2_cohort_points_counts_matured_users_and_means_them():
    cohort = _cohort(
        [("u1", "a", 365, 1.0), ("u2", "a", 45, -3.0), ("u3", "a", 7, 10.0), ("u4", "b", 100, 0.5)]
    )
    points = cohort_points(cohort, "a")
    by_n = dict(zip(HORIZONS, zip(points.ftd_count, points.mean)))
    assert by_n[7] == (3, pytest.approx((8.0 + 4.0 + 17.0) / 3))
    assert by_n[40] == (2, pytest.approx((41.0 + 37.0) / 2))
    assert by_n[50] == (1, pytest.approx(51.0))
    assert by_n[360] == (1, pytest.approx(361.0))

    assert cohort_points(cohort, "nobody") == Points(ZEROS, NONES)


# --- prior_mean (docs/specs/same_user_factors.md) ----------------------------

COUNTS = (10,) * 3 + (0,) * 14
MEANS = (1.0, 2.0, 3.0) + (None,) * 14


def test_same_user__s2_prior_mean_defaults_to_all_none():
    assert Points(COUNTS, MEANS).prior_mean == NONES


def test_same_user__s2_points_accepts_prior_mean_where_counted():
    points = Points(COUNTS, MEANS, (None, 1, None) + (None,) * 14)
    assert points.prior_mean == (None, 1.0, None) + (None,) * 14
    assert type(points.prior_mean[1]) is float
    Points(COUNTS, MEANS, (None, -0.5, 2.5) + (None,) * 14)


@pytest.mark.parametrize(
    "prior",
    [
        NONES[:-1],  # 16 horizons
        (1.0,) + NONES[1:],  # a value at D7
        (None, None, None, 1.0) + NONES[4:],  # a value where the count is 0
        (None, float("nan")) + NONES[2:],
        (None, float("inf")) + NONES[2:],
        (None, True) + NONES[2:],
        (None, "1") + NONES[2:],
    ],
)
def test_same_user__s2_points_rejects_malformed_prior_mean(prior):
    with pytest.raises(PointsError):
        Points(COUNTS, MEANS, prior)


def test_same_user__s1_cohort_points_prior_mean_is_over_the_users_matured_to_b():
    # u2 matures to D40 but not D50; u3 only to D7
    cohort = _cohort(
        [("u1", "a", 365, 1.0), ("u2", "a", 45, -3.0), ("u3", "a", 7, 10.0), ("u4", "b", 100, 0.5)]
    )
    points = cohort_points(cohort, "a")
    by_n = dict(zip(HORIZONS, points.prior_mean))
    assert by_n[7] is None
    assert by_n[14] == pytest.approx((8.0 + 4.0) / 2)  # vtd_d7 of u1, u2 (not u3)
    assert by_n[40] == pytest.approx((31.0 + 27.0) / 2)  # vtd_d30 of u1, u2
    assert by_n[50] == pytest.approx(41.0)  # vtd_d40 of u1 only: u2 has left
    assert by_n[360] == pytest.approx(331.0)


def test_same_user__s1_same_user_growth_ignores_users_leaving():
    cohort = _cohort([("u1", "a", 365, 1.0), ("u2", "a", 45, -3.0), ("u3", "a", 7, 10.0)])
    points = cohort_points(cohort, "a")
    # vtd = base + n, so growth on fixed users from a to b is exactly b - a,
    # while the open mean also moves as users leave (D40 -> D50 here)
    for a, b, mean, prior in zip(HORIZONS, HORIZONS[1:], points.mean[1:], points.prior_mean[1:]):
        assert mean - prior == pytest.approx(b - a)
    by_n = dict(zip(HORIZONS, points.mean))
    assert by_n[50] - by_n[40] != pytest.approx(10.0)


def test_same_user__s1_cohort_points_empty_segment_has_no_prior_mean():
    cohort = _cohort([("u1", "a", 365, 1.0)])
    assert cohort_points(cohort, "nobody").prior_mean == NONES
    assert cohort_points(_cohort([("u1", "a", 7, 1.0)]), "a").prior_mean == NONES
