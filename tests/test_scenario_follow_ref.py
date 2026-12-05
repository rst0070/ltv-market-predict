"""FollowReference (scenario_futures B-4, B-5, B-6, B-7)."""

import numpy as np
import pandas as pd
import pytest

from ltv.scenario.base import Reason, ScenarioNotApplicable
from ltv.scenario.c_pace import CPace
from ltv.scenario.follow_ref import FollowReference
from stubs import ac2_segment, real_truth, reference_curve

LATE = [f"vtd_d{n}" for n in (60, 90, 120, 150, 180, 210, 240, 270, 300, 330, 360)]


def ref_ac6():
    return reference_curve(lambda n: min(n, 60) / 5)


def reason_of(fill, users):
    with pytest.raises(ScenarioNotApplicable) as e:
        fill.fill(users, np.random.default_rng(0))
    return e.value.segment, e.value.reason


def test_scenario_futures__ac_6():
    reference = ref_ac6()
    assert set(reference["value_type"]) == {"observed", "extrapolated"}
    # F = D20, M_F = 6, ref(20) = 4: relative grows by 1.5x the reference's gains.
    a = FollowReference(reference, "A", min_users=2).fill(ac2_segment(), np.random.default_rng(0))
    assert a.set_index("user_id").loc["a", LATE].tolist() == pytest.approx([16.0] * len(LATE))
    absolute = FollowReference(reference, "A", min_users=2, scale="absolute")
    a = absolute.fill(ac2_segment(), np.random.default_rng(0))
    assert a.set_index("user_id").loc["a", LATE].tolist() == pytest.approx([12.0] * len(LATE))


def test_scenario_futures__ac_6_reference_is_copied():
    reference = ref_ac6()
    fill = FollowReference(reference, "A", min_users=2)
    before = fill.fill(ac2_segment(), np.random.default_rng(0))
    snapshot = reference.copy()
    reference["vtd"] = -1.0
    pd.testing.assert_frame_equal(fill.fill(ac2_segment(), np.random.default_rng(0)), before)
    FollowReference(snapshot, "A", min_users=2).fill(ac2_segment(), np.random.default_rng(1))
    pd.testing.assert_frame_equal(snapshot, ref_ac6())


def test_scenario_futures__ac_7():
    other_market = ref_ac6().assign(market="B")
    assert reason_of(FollowReference(other_market, "A", min_users=2), ac2_segment()) == (
        "seg_a",
        Reason.NO_REFERENCE,
    )
    gap = ref_ac6()
    gap.loc[gap["horizon_days"] == 40, "vtd"] = float("nan")
    assert (
        reason_of(FollowReference(gap, "A", min_users=2), ac2_segment())[1] == Reason.NO_REFERENCE
    )

    negated = ac2_segment(sign=-1.0)
    relative = FollowReference(ref_ac6(), "A", min_users=2)
    assert reason_of(relative, negated)[1] == Reason.NONPOSITIVE_ANCHOR
    absolute = FollowReference(ref_ac6(), "A", min_users=2, scale="absolute")
    out = absolute.fill(negated, np.random.default_rng(0))
    assert out.filter(like="vtd_").notna().all().all()


def test_scenario_futures__ac_7_check_order():
    # no_frontier before no_reference; no_reference before nonpositive_anchor.
    empty = ref_ac6().iloc[0:0]
    assert (
        reason_of(FollowReference(empty, "A", min_users=5), ac2_segment())[1] == Reason.NO_FRONTIER
    )
    assert (
        reason_of(FollowReference(empty, "A", min_users=2), ac2_segment(-1.0))[1]
        == Reason.NO_REFERENCE
    )


def test_scenario_futures__ac_8():
    ref = ref_ac6()
    names = [
        CPace(500).name,
        CPace(30).name,
        FollowReference(ref, "A", 500).name,
        FollowReference(ref, "A", 30).name,
        FollowReference(ref, "B", 500).name,
        FollowReference(ref, "A", 500, scale="absolute").name,
    ]
    assert all(isinstance(n, str) and n.strip() for n in names)
    assert len(set(names)) == len(names)
    assert CPace(500).name == CPace().name
    assert (
        FollowReference(ref, "B", 30, "absolute").name
        == FollowReference(ref, "B", 30, "absolute").name
    )

    for bad in (
        lambda: FollowReference(ref, "C"),
        lambda: FollowReference(ref, "A", scale="x"),
        lambda: FollowReference(ref, "A", min_users=0),
        lambda: CPace(min_users=0),
    ):
        with pytest.raises(ValueError):
            bad()


def test_scenario_futures__ac_9():
    cases = [
        ("aurora", "A", "relative", 69.42),
        ("aurora", "B", "relative", 56.37),
        ("dune", "A", "relative", 38.81),
        ("dune", "B", "relative", 49.50),
        ("borealis", "A", "absolute", 39.54),
    ]
    from ltv.data import load_reference

    reference = load_reference()
    for segment, market, scale, value in cases:
        fill = FollowReference(reference, market, min_users=500, scale=scale)
        truth = real_truth({segment: fill})
        assert truth[(f"segment_{segment}", 360)][0] == pytest.approx(value, abs=0.01), (
            segment,
            market,
            scale,
        )
