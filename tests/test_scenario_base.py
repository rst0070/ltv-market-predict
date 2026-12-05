"""per_segment: exactly one fill per segment, and names that tell configurations apart (B-2)."""

import pandas as pd

from ltv.horizons import HORIZONS, vtd_col
from ltv.scenario.base import Reason, ScenarioNotApplicable, per_segment
from ltv.scenario.plateau import Plateau
from stubs import ConstantFill


def cohort_of(segments):
    """One user per segment, observed for 10 days."""
    rows = []
    for i, segment in enumerate(segments):
        row = {"user_id": f"u{i}", "segment": segment, "days_observed": 10}
        row.update({vtd_col(n): (1.0 if n <= 10 else float("nan")) for n in HORIZONS})
        rows.append(row)
    return pd.DataFrame(rows)


def raised_by(scenario, cohort):
    try:
        scenario(cohort)
    except ScenarioNotApplicable as e:
        return e
    return None


def test_scenario_fills__ac_2():
    cohort = cohort_of(["seg_a", "seg_b"])

    missing = raised_by(per_segment({"seg_a": Plateau()}, seed=0), cohort)
    assert missing is not None
    assert (missing.segment, missing.reason) == ("seg_b", Reason.MISSING_FILL)
    assert missing.reason == "missing_fill"

    fills = {"seg_a": Plateau(), "seg_b": Plateau(), "seg_x": Plateau()}
    unknown = raised_by(per_segment(fills, seed=0), cohort)
    assert unknown is not None
    assert (unknown.segment, unknown.reason) == ("seg_x", Reason.UNKNOWN_SEGMENT)
    assert unknown.reason == "unknown_segment"


def test_scenario_fills__ac_3():
    def config(b_fill, seed):
        return per_segment({"seg_a": Plateau(), "seg_b": b_fill}, seed=seed)

    base = config(ConstantFill("stub_one"), seed=0)
    same = config(ConstantFill("stub_one"), seed=0)
    other_seed = config(ConstantFill("stub_one"), seed=1)
    other_fill = config(ConstantFill("stub_two"), seed=0)

    assert base.name == same.name
    assert base.name != other_seed.name
    assert base.name != other_fill.name
