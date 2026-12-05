"""The only reader of data/*.parquet, and the only place the maturity mask is applied."""

from pathlib import Path

import pandas as pd

from ltv.horizons import HORIZONS, vtd_col

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
COHORT_PATH = DATA_DIR / "market_c_user_level.parquet"
REFERENCE_PATH = DATA_DIR / "markets_ab_reference_curves.parquet"


class SourceDataError(ValueError):
    """The source extract breaks an assumption the Cohort relies on."""


def load_cohort(path=COHORT_PATH) -> pd.DataFrame:
    """Load Market C users as a Cohort: vtd_dN is NA exactly when days_observed < N.

    The source carries values in immature cells too, so those are masked here.
    A duplicated user_id, a days_observed that is not an int >= 0, or a null in
    a mature cell raises SourceDataError.
    """
    cohort = pd.read_parquet(path)
    _check_users(cohort)
    for n in HORIZONS:
        col = vtd_col(n)
        mature = cohort["days_observed"] >= n
        missing = mature & cohort[col].isna()
        if missing.any():
            first = cohort.loc[missing].iloc[0]
            raise SourceDataError(
                f"user {first['user_id']} has a null {col} at days_observed "
                f"{first['days_observed']} (horizon {n} is mature)"
            )
        cohort[col] = cohort[col].where(mature)
    return cohort


def _check_users(cohort: pd.DataFrame) -> None:
    """Enforce the Cohort's column rules: unique user_id, days_observed an int >= 0."""
    dup = cohort["user_id"].duplicated()
    if dup.any():
        raise SourceDataError(f"user_id {cohort.loc[dup, 'user_id'].iloc[0]} is not unique")
    days = cohort["days_observed"]
    _raise_for_days(cohort, days.isna(), "null")
    numeric = pd.api.types.is_numeric_dtype(days) and not pd.api.types.is_bool_dtype(days)
    if not numeric:
        _raise_for_days(cohort, days.notna(), "not an integer")
    _raise_for_days(cohort, days % 1 != 0, "not an integer")
    _raise_for_days(cohort, days < 0, "negative")
    cohort["days_observed"] = days.astype("int64")


def _raise_for_days(cohort: pd.DataFrame, bad: pd.Series, problem: str) -> None:
    if bad.any():
        first = cohort.loc[bad].iloc[0]
        raise SourceDataError(
            f"user {first['user_id']} has days_observed {first['days_observed']}: {problem}"
        )


def load_reference(path=REFERENCE_PATH) -> pd.DataFrame:
    """Load the Market A/B reference curves unchanged."""
    return pd.read_parquet(path)
