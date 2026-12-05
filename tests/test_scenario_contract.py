"""Every shipped generator, used for every segment of the real cohort, is a valid fill (B-1)."""

import pandas as pd
import pytest

from ltv.data import load_cohort, load_reference
from ltv.fixtures import KnownCellModified, scenario_fixture
from ltv.scenario.base import per_segment
from ltv.scenario.plateau import Plateau

SHIPPED = [Plateau]


@pytest.mark.parametrize("generator", SHIPPED, ids=lambda g: g.__name__)
def test_scenario_fills__ac_1(generator):
    cohort, reference = load_cohort(), load_reference()
    scenario = per_segment({segment: generator() for segment in set(cohort["segment"])}, seed=0)
    error = None
    try:
        scenario_fixture(cohort, reference, scenario, id=scenario.name)
    except KnownCellModified as e:
        error = e
    assert error is None, f"fixture rejected the fill: {error}"
    pd.testing.assert_frame_equal(scenario(cohort), scenario(cohort))
