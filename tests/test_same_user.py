import pytest

from ltv.data import load_cohort, load_reference
from ltv.evidence import Evidence, Points, c_evidence
from ltv.horizons import HORIZONS
from ltv.strategies.aurora import Aurora
from ltv.strategies.baseline import Baseline
from ltv.strategies.same_user import SameUser, chained_points
from ltv.strategy import check_curve


def _points(counts, means, priors=None):
    pad = len(HORIZONS) - len(counts)
    priors = priors if priors is not None else [None] * len(counts)
    return Points(tuple(counts) + (0,) * pad, tuple(means) + (None,) * pad, tuple(priors) + (None,) * pad)


# Five reliable horizons. The open mean dips at D30 because a big user leaves;
# on the same users every step grows by 1.
COUNTS = [900, 800, 700, 600, 500, 100]
MEANS = [1.0, 2.5, 3.0, 2.0, 5.5, 50.0]
PRIORS = [None, 1.5, 2.0, 1.0, 4.5, 40.0]


def test_reliable_means_become_the_same_user_chain():
    p = chained_points(_points(COUNTS, MEANS, PRIORS), min_ftd=500)
    assert p.mean[:5] == pytest.approx((1.0, 2.0, 3.0, 4.0, 5.0))


def test_unreliable_cells_counts_and_priors_are_untouched():
    src = _points(COUNTS, MEANS, PRIORS)
    p = chained_points(src, min_ftd=500)
    assert p.mean[5:] == src.mean[5:]
    assert p.ftd_count == src.ftd_count and p.prior_mean == src.prior_mean


def test_without_prior_means_the_points_are_unchanged():
    src = _points(COUNTS, MEANS)
    assert chained_points(src, min_ftd=500) is src


def test_chain_stops_at_the_first_missing_prior():
    priors = [None, 1.5, None, 1.0, 4.5, 40.0]
    p = chained_points(_points(COUNTS, MEANS, priors), min_ftd=500)
    assert p.mean[:5] == pytest.approx((1.0, 2.0, 3.0, 2.0, 5.5))


def test_negative_steps_are_kept():
    p = chained_points(_points([900, 800, 700], [5.0, -3.0, -2.0], [None, 4.0, -3.5]), min_ftd=500)
    assert p.mean[:3] == pytest.approx((5.0, -2.0, -0.5))


def test_wraps_the_inner_strategy_on_chained_points():
    ev = Evidence("s", _points(COUNTS, MEANS, PRIORS), None)
    curve = SameUser(Baseline()).estimate(ev)
    check_curve(curve)
    chained = Evidence("s", chained_points(ev.target, 500), None)
    assert [e.value for e in curve] == [e.value for e in Baseline().estimate(chained)]
    assert [e.source for e in curve] == [e.source for e in Baseline().estimate(chained)]
    assert all("same-user chain (D6)" in e.reason for e in curve)


def test_without_prior_means_it_is_the_inner_strategy():
    ev = Evidence("s", _points(COUNTS, MEANS), None)
    assert SameUser(Baseline()).estimate(ev) == Baseline().estimate(ev)


def test_name_carries_the_inner_strategy():
    assert SameUser(Aurora()).name == "same_user+aurora"


def test_real_aurora_curve_is_valid():
    cohort, reference = load_cohort(), load_reference()
    curve = SameUser(Aurora()).estimate(c_evidence(cohort, reference, "segment_aurora"))
    check_curve(curve)
    values = [e.value for e in curve]
    assert values == sorted(values)
