"""Stub fills and stub strategies for exercising the harness. No real logic."""

import pandas as pd

from ltv.horizons import HORIZONS, vtd_col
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


class MalformedCurve(Strategy):
    """Returns a curve missing its last horizon."""

    name = "stub_malformed_curve"

    def estimate(self, evidence, segment):
        return curve_of(lambda n: 1.0)[:-1]


class MutatesEvidence(Strategy):
    """Records a copy of the cohort it was given, then changes the evidence in place."""

    name = "stub_mutates_evidence"

    def __init__(self):
        self.seen: list[pd.DataFrame] = []

    def estimate(self, evidence, segment):
        self.seen.append(evidence.cohort.copy())
        evidence.cohort[VTD_COLS] = -1.0
        evidence.cohort.drop(index=evidence.cohort.index[:1], inplace=True)
        evidence.reference.drop(index=evidence.reference.index, inplace=True)
        return curve_of(lambda n: 1.0)
