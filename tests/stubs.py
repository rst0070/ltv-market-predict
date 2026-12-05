"""Stub fills and stub strategies for exercising the harness. No real logic."""

import pandas as pd

from ltv.horizons import HORIZONS, vtd_col
from ltv.scenario.base import SegmentFill
from ltv.strategy import HorizonEstimate, Strategy

VTD_COLS = [vtd_col(n) for n in HORIZONS]


def fill_na_with(value: float):
    """A well-behaved fill: every NA vtd cell becomes `value`, known cells untouched."""

    def fill(cohort: pd.DataFrame) -> pd.DataFrame:
        out = cohort.copy()
        out[VTD_COLS] = out[VTD_COLS].fillna(value)
        return out

    return fill


def fill_and_change(user_id: str, horizon: int, value: float, fill_value: float = 0.0):
    """Fills every NA cell, then overwrites one cell (meant to be a known one)."""

    def fill(cohort: pd.DataFrame) -> pd.DataFrame:
        out = fill_na_with(fill_value)(cohort)
        out.loc[out["user_id"] == user_id, vtd_col(horizon)] = value
        return out

    return fill


def fill_but_leave(user_id: str, horizon: int, fill_value: float = 0.0):
    """Fills every NA cell except one, which it leaves NA."""

    def fill(cohort: pd.DataFrame) -> pd.DataFrame:
        out = fill_na_with(fill_value)(cohort)
        out.loc[out["user_id"] == user_id, vtd_col(horizon)] = float("nan")
        return out

    return fill


def ConstantFill(name: str = "stub_constant", value: float = 0.0) -> SegmentFill:
    """A SegmentFill that sets every NA vtd cell to `value`. SegmentFill requires `name`
    as a class attribute, so each call defines a subclass named `name`."""

    def fill(self, users, rng):
        return fill_na_with(value)(users)

    return type("ConstantFill", (SegmentFill,), {"name": name, "fill": fill})()


def curve_of(value_at) -> tuple[HorizonEstimate, ...]:
    """A curve with value_at(n) at every horizon; None becomes an abstention."""
    return tuple(
        HorizonEstimate(n, v, "unavailable" if v is None else "observed", "stub")
        for n in HORIZONS
        for v in [value_at(n)]
    )


class ValueUpTo(Strategy):
    """Values every horizon up to `last` with `value`, and abstains after it."""

    name = "stub_value_up_to"

    def __init__(self, value: float, last: int):
        self.value, self.last = value, last

    def estimate(self, evidence, segment):
        return curve_of(lambda n: self.value if n <= self.last else None)


class MalformedOn(Strategy):
    """Returns a well-formed curve, except on `segment`, where the last horizon is
    missing. Records the segments it was asked for."""

    name = "stub_malformed_on"

    def __init__(self, segment: str):
        self.segment = segment
        self.calls: list[str] = []

    def estimate(self, evidence, segment):
        self.calls.append(segment)
        curve = curve_of(lambda n: 1.0)
        return curve[:-1] if segment == self.segment else curve


class MutatesEvidence(Strategy):
    """Records a copy of the cohort and reference it was given, then changes the
    evidence in place."""

    name = "stub_mutates_evidence"

    def __init__(self):
        self.seen: list[pd.DataFrame] = []
        self.seen_reference: list[pd.DataFrame] = []

    def estimate(self, evidence, segment):
        self.seen.append(evidence.cohort.copy())
        self.seen_reference.append(evidence.reference.copy())
        evidence.cohort[VTD_COLS] = -1.0
        del evidence.cohort["days_observed"]
        evidence.reference["vtd"] = -1.0
        return curve_of(lambda n: 1.0)


def segment_users(users: dict[str, tuple[int, dict[int, float]]], segment: str = "seg_a"):
    """One segment's rows: {user_id: (days_observed, {horizon: vtd})}. Horizons not
    given are NA, so pass every horizon up to days_observed."""
    rows = []
    for user_id, (days, values) in users.items():
        row = {"user_id": user_id, "segment": segment, "days_observed": days}
        row.update({vtd_col(n): values.get(n, float("nan")) for n in HORIZONS})
        rows.append(row)
    return pd.DataFrame(rows)


def ac2_segment(sign: float = 1.0) -> pd.DataFrame:
    """scenario_futures AC-2: a (20 days; 1, 3, 4), b (20; 3, 5, 8), c (7; 2), d (3).
    `sign` = -1 negates every value."""
    return segment_users(
        {
            "a": (20, {7: sign * 1.0, 14: sign * 3.0, 20: sign * 4.0}),
            "b": (20, {7: sign * 3.0, 14: sign * 5.0, 20: sign * 8.0}),
            "c": (7, {7: sign * 2.0}),
            "d": (3, {}),
        }
    )


def reference_curve(value_at, market: str = "A", segment: str = "seg_a") -> pd.DataFrame:
    """A reference frame with one curve: vtd = value_at(n) at every horizon, the first
    half `observed` and the rest `extrapolated`."""
    return pd.DataFrame(
        {
            "market": market,
            "segment": segment,
            "horizon_days": list(HORIZONS),
            "ftd_count": pd.array([100] * len(HORIZONS), dtype="Int64"),
            "vtd": [float(value_at(n)) for n in HORIZONS],
            "value_type": ["observed" if i < 8 else "extrapolated" for i in range(len(HORIZONS))],
        }
    )


def real_truth(fills: dict[str, SegmentFill]):
    """Build a scenario fixture from the real cohort restricted to `fills`' segments
    (short names, e.g. "aurora"), each filled by its SegmentFill; return its truth."""
    from ltv.data import load_cohort, load_reference
    from ltv.fixtures import scenario_fixture
    from ltv.scenario.base import per_segment

    cohort, reference = load_cohort(), load_reference()
    named = {f"segment_{s}": fill for s, fill in fills.items()}
    cohort = cohort[cohort["segment"].isin(named.keys())].reset_index(drop=True)
    scenario = per_segment(named, seed=0)
    return scenario_fixture(cohort, reference, scenario, id=scenario.name).truth
