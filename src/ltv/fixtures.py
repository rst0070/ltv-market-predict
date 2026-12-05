"""Fixtures: what a strategy sees (known) and the truth it is scored against."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Literal

import pandas as pd

from ltv.evidence import Evidence
from ltv.horizons import HORIZONS, vtd_col


class Change(StrEnum):
    """How a fill broke the scenario guard. KnownCellModified.change is one of these."""

    MODIFIED = "modified"  # a non-NA cell of the input cohort changed
    UNFILLED = "unfilled"  # an NA cell was left NA
    SHAPE = "shape"  # the fill's rows (user_id, order) or columns differ from the input


class KnownCellModified(ValueError):
    """A fill changed a known cell or left an NA cell unfilled."""

    def __init__(
        self,
        change: Change,
        user_id: str | None = None,
        column: str | None = None,
        horizon: int | None = None,
    ):
        super().__init__(f"{change}: user {user_id}, column {column}")
        self.change = change
        self.user_id = user_id
        self.column = column
        self.horizon = horizon


@dataclass(frozen=True, eq=False)
class Fixture:
    id: str
    kind: Literal["backtest", "scenario"]
    known: Evidence
    truth: Mapping[tuple[str, int], tuple[float, int]]


def scenario_fixture(
    cohort: pd.DataFrame,
    reference: pd.DataFrame,
    fill: Callable[[pd.DataFrame], pd.DataFrame],
    id: str,
) -> Fixture:
    """Build a scenario fixture (B-3).

    `fill` returns the cohort with every NA cell filled. The known part is the
    input cohort itself. The fill's output is used only to compute truth: at
    every (segment, horizon), the mean over all filled users and their count.
    A fill that changes a known cell, leaves an NA cell, or changes the rows or
    columns raises KnownCellModified.
    """
    filled = fill(cohort.copy())
    _guard(cohort, filled)
    truth = {}
    for segment, users in filled.groupby("segment", sort=True):
        for n in HORIZONS:
            truth[(segment, n)] = (float(users[vtd_col(n)].mean()), len(users))
    return Fixture(id=id, kind="scenario", known=Evidence(cohort, reference), truth=truth)


def _guard(cohort: pd.DataFrame, filled: pd.DataFrame) -> None:
    same_shape = (
        isinstance(filled, pd.DataFrame)
        and list(filled.columns) == list(cohort.columns)
        and filled.index.equals(cohort.index)
        and filled["user_id"].equals(cohort["user_id"])
    )
    if not same_shape:
        raise KnownCellModified(Change.SHAPE)
    horizon_of = {vtd_col(n): n for n in HORIZONS}
    for column in cohort.columns:
        before, after = cohort[column], filled[column]
        known = before.notna()
        modified = known & ~(after == before)
        unfilled = ~known & after.isna()
        for change, bad in ((Change.MODIFIED, modified), (Change.UNFILLED, unfilled)):
            if bad.any():
                user_id = cohort.loc[bad, "user_id"].iloc[0]
                raise KnownCellModified(change, user_id, column, horizon_of.get(column))
