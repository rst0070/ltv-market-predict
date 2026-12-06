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
