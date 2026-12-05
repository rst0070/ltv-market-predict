"""Every shipped generator, on every real segment where it applies, is a valid fill
(scenario_fills B-1, scenario_futures B-7)."""

import pandas as pd
import pytest

from ltv.data import load_cohort, load_reference
from ltv.fixtures import KnownCellModified, scenario_fixture
from ltv.scenario.base import ScenarioNotApplicable, per_segment
from ltv.scenario.c_pace import CPace
from ltv.scenario.follow_ref import FollowReference

MIN_USERS = {
    "aurora": 500,
    "borealis": 500,
    "cobalt": 500,
    "dune": 500,
    "ember": 30,
    "fjord": 30,
    "grove": 30,
    "harbor": 30,
}

SHIPPED = {
    "c_pace": lambda ref, m: CPace(m),
    "follow_A_relative": lambda ref, m: FollowReference(ref, "A", m),
    "follow_B_relative": lambda ref, m: FollowReference(ref, "B", m),
    "follow_A_absolute": lambda ref, m: FollowReference(ref, "A", m, scale="absolute"),
    "follow_B_absolute": lambda ref, m: FollowReference(ref, "B", m, scale="absolute"),
}


@pytest.mark.parametrize("config", SHIPPED)
def test_scenario_fills__ac_1(config):
    cohort, reference = load_cohort(), load_reference()
    applies = {}
    for segment in sorted(set(cohort["segment"])):
        fill = SHIPPED[config](reference, MIN_USERS[segment.removeprefix("segment_")])
        users = cohort[cohort["segment"] == segment].copy()
        try:
            fill.fill(users, None)
        except ScenarioNotApplicable:
            continue
        applies[segment] = fill
    assert applies, f"{config} applies to no real segment"

    subset = cohort[cohort["segment"].isin(applies.keys())].reset_index(drop=True)
    scenario = per_segment(applies, seed=0)
    error = None
    try:
        scenario_fixture(subset, reference, scenario, id=scenario.name)
    except KnownCellModified as e:
        error = e
    assert error is None, f"fixture rejected the fill: {error}"
    pd.testing.assert_frame_equal(scenario(subset), scenario(subset))
