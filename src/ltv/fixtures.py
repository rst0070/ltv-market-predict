"""Fixtures: what a strategy sees (known) and the truth it is scored against."""

import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import Literal

import pandas as pd

from ltv.data import check_cohort
from ltv.evidence import Evidence
from ltv.horizons import HORIZONS, vtd_col


class Change(StrEnum):
    """How a fill broke the scenario guard. KnownCellModified.change is one of these."""

    MODIFIED = "modified"  # a non-NA cell of the input cohort changed (setting it NA included)
    UNFILLED = "unfilled"  # an NA cell was left NA
    NONFINITE = "nonfinite"  # an NA cell was filled with +/-inf
    SHAPE = "shape"  # the fill's rows (user_id, order) or columns differ from the input


class KnownCellModified(ValueError):
    """A fill broke the scenario guard. `change` says how:

    - MODIFIED: a non-NA input cell changed; user_id, column and horizon name it.
    - UNFILLED: an NA input cell is still NA; user_id, column and horizon name it.
    - NONFINITE: an NA input cell was filled with +/-inf; user_id, column and
      horizon name it.
    - SHAPE: the fill's rows, row order, user_ids or columns differ from the input
      (or it returned no DataFrame); user_id, column and horizon are None and the
      message says what differed.

    horizon is None when the column is not a vtd_* column.
    """

    def __init__(
        self,
        change: Change,
        user_id: str | None = None,
        column: str | None = None,
        horizon: int | None = None,
        detail: str | None = None,
    ):
        where = f"user {user_id}, column {column}" if column is not None else detail
        super().__init__(f"{change}: {where}")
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

    The input must satisfy the Cohort invariant (check_cohort raises CohortError
    before the fill runs). `fill` returns the cohort with every NA cell filled
    with a finite value. The known part is a
    copy of the input cohort taken at build time, so later edits to the input
    cannot make known and truth disagree. Truth is read-only. The fill's output is used only to compute truth: at
    every (segment, horizon), the mean over all filled users and their count.
    A fill that changes a known cell, leaves an NA cell, writes +/-inf, or
    changes the rows or columns raises KnownCellModified.
    """
    check_cohort(cohort)
    known = cohort.copy()
    filled = fill(known.copy())
    _guard(known, filled)
    truth = {}
    for segment, users in filled.groupby("segment", sort=True):
        for n in HORIZONS:
            truth[(segment, n)] = (float(users[vtd_col(n)].mean()), len(users))
    return Fixture(
        id=id,
        kind="scenario",
        known=Evidence(known, reference.copy()),
        truth=MappingProxyType(truth),
    )


def _shape_problem(cohort: pd.DataFrame, filled: object) -> str | None:
    """Say how the fill's rows or columns differ from the input, or None if they match."""
    if not isinstance(filled, pd.DataFrame):
        return f"fill returned {type(filled).__name__}, not a DataFrame"
    cols, got = list(cohort.columns), list(filled.columns)
    if got != cols:
        missing = [c for c in cols if c not in got]
        extra = [c for c in got if c not in cols]
        if missing or extra:
            return f"columns differ: missing {missing}, extra {extra}"
        return "column order differs"
    if len(filled) != len(cohort):
        return f"rows differ: {len(cohort)} in the input, {len(filled)} from the fill"
    ids, got_ids = set(cohort["user_id"]), set(filled["user_id"])
    if got_ids != ids:
        return (
            f"user_ids differ: missing {sorted(ids - got_ids)[:5]}, "
            f"extra {sorted(got_ids - ids, key=str)[:5]}"
        )
    if not (filled.index.equals(cohort.index) and filled["user_id"].equals(cohort["user_id"])):
        return "row order or index differs"
    return None


def _guard(cohort: pd.DataFrame, filled: pd.DataFrame) -> None:
    problem = _shape_problem(cohort, filled)
    if problem is not None:
        raise KnownCellModified(Change.SHAPE, detail=problem)
    horizon_of = {vtd_col(n): n for n in HORIZONS}
    for column in cohort.columns:
        before, after = cohort[column], filled[column]
        known = before.notna()
        # A known cell set to NaN or pd.NA compares as False or NA: both count as modified.
        same = (after == before).fillna(False).astype(bool)
        modified = known & ~same
        unfilled = ~known & after.isna()
        nonfinite = ~known & after.isin([math.inf, -math.inf])
        for change, bad in (
            (Change.MODIFIED, modified),
            (Change.UNFILLED, unfilled),
            (Change.NONFINITE, nonfinite),
        ):
            if bad.any():
                user_id = cohort.loc[bad, "user_id"].iloc[0]
                raise KnownCellModified(change, user_id, column, horizon_of.get(column))
