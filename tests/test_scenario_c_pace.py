"""CPace and the shared growth rule (scenario_futures B-1, B-2, B-3, B-7)."""

import importlib

import numpy as np
import pandas as pd
import pytest

from ltv.horizons import HORIZONS, vtd_col
from ltv.scenario.base import Reason, ScenarioNotApplicable
from ltv.scenario.c_pace import CPace
from stubs import ac2_segment, real_truth, segment_users

VTD_COLS = [vtd_col(n) for n in HORIZONS]


def row(frame, user_id):
    return frame.set_index("user_id").loc[user_id]


def test_scenario_futures__ac_1():
    with pytest.raises(ModuleNotFoundError):
        importlib.import_module("ltv.scenario.plateau")
    assert importlib.import_module("ltv.scenario.c_pace").CPace is CPace


def test_scenario_futures__ac_2():
    users = ac2_segment()
    out_0 = CPace(min_users=2).fill(users.copy(), np.random.default_rng(0))
    out_1 = CPace(min_users=2).fill(users.copy(), np.random.default_rng(1))

    c, d = row(out_0, "c"), row(out_0, "d")
    assert (c["vtd_d14"], c["vtd_d20"]) == pytest.approx((4.0, 6.0))
    assert (d["vtd_d7"], d["vtd_d14"], d["vtd_d20"]) == pytest.approx((2.0, 4.0, 6.0))
    known = users[VTD_COLS].notna()
    assert (out_0[VTD_COLS][known] == users[VTD_COLS][known]).sum().sum() == known.sum().sum()
    assert out_0[VTD_COLS].notna().all().all()
    pd.testing.assert_frame_equal(out_0, out_1)


def test_scenario_futures__ac_3():
    a = row(CPace(min_users=2).fill(ac2_segment(), np.random.default_rng(0)), "a")
    assert a["vtd_d30"] == pytest.approx(7.0)
    assert a["vtd_d360"] == pytest.approx(106.0)

    # F = D120 (two users matured there), so G = D30: pace = mean((vtd_120 - vtd_30) / 90).
    def user(days, at30, at120):
        return (
            days,
            {
                n: (at30 * n / 30 if n <= 30 else at30 + (at120 - at30) * (n - 30) / 90)
                for n in HORIZONS
                if n <= days
            },
        )

    users = segment_users(
        {"p": user(130, 3.0, 12.0), "q": user(125, 6.0, 24.0), "r": user(40, 1.0, 9.0)}
    )
    out = CPace(min_users=2).fill(users, np.random.default_rng(0))
    pace = ((12.0 - 3.0) / 90 + (24.0 - 6.0) / 90) / 2
    p = row(out, "p")
    assert p["vtd_d150"] - p["vtd_d120"] == pytest.approx(pace * 30)
    assert p["vtd_d360"] - p["vtd_d150"] == pytest.approx(pace * 210)


def test_scenario_futures__ac_4():
    with pytest.raises(ScenarioNotApplicable) as e:
        CPace(min_users=5).fill(ac2_segment(), np.random.default_rng(0))
    assert (e.value.segment, e.value.reason) == ("seg_a", Reason.NO_FRONTIER)


@pytest.mark.parametrize("min_users", [0, -1, 1.5, True, "500"])
def test_scenario_futures__c_pace_rejects_min_users(min_users):
    with pytest.raises(ValueError):
        CPace(min_users=min_users)


def test_scenario_futures__ac_5():
    expected = {"aurora": 39.91, "borealis": 40.25, "cobalt": -160.72, "dune": 50.15}
    truth = real_truth({s: CPace(min_users=500) for s in expected})
    for segment, value in expected.items():
        assert truth[(f"segment_{segment}", 360)][0] == pytest.approx(value, abs=0.01)
