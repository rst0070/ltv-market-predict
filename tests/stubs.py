"""Stub fills (and, later, stub strategies) for exercising the harness. No real logic."""

import pandas as pd

from ltv.horizons import HORIZONS, vtd_col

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
