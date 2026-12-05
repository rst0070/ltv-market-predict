"""Fixtures: what a strategy sees (known) and the truth it is scored against."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Literal

import pandas as pd

from ltv.evidence import Evidence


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
    return Fixture(id=id, kind="scenario", known=Evidence(cohort, reference), truth={})
