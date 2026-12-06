"""The only reader of data/*.parquet, and the only place the maturity mask is applied."""

from enum import StrEnum
from pathlib import Path

import pandas as pd

from ltv.horizons import HORIZONS, vtd_col

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
COHORT_PATH = DATA_DIR / "market_c_user_level.parquet"
REFERENCE_PATH = DATA_DIR / "markets_ab_reference_curves.parquet"


class SourceDataError(ValueError):
    """The source extract breaks an assumption the Cohort relies on."""


class CohortRule(StrEnum):
    """The Cohort invariant rules check_cohort enforces. CohortError.rule is one of these."""

    COLUMNS = "columns"  # days_observed, user_id, segment and every vtd_dN column are present
    SEGMENT = "segment"  # a user's segment is NA
    IMMATURE_VALUE = "immature_value"  # vtd_dN holds a value while days_observed < N
    MATURE_NA = "mature_na"  # vtd_dN is NA while days_observed >= N


class CohortError(ValueError):
    """A frame breaks the Cohort invariant. `rule` names the first violated CohortRule;
    user_id and horizon name the first offending cell (None for COLUMNS)."""

    def __init__(
        self,
        rule: CohortRule,
        message: str,
        user_id: str | None = None,
        horizon: int | None = None,
    ):
        super().__init__(f"{rule}: {message}")
        self.rule = rule
        self.user_id = user_id
        self.horizon = horizon


def load_cohort(path=COHORT_PATH) -> pd.DataFrame:
    """Load Market C users as a Cohort: vtd_dN is NA exactly when days_observed < N.

    The source carries values in immature cells too, so those are masked here.
    A duplicated user_id, a days_observed that is not an int >= 0, or a null in
    a mature cell raises SourceDataError, and so does a missing or wrongly typed
    user_id, segment or vtd_dN column. vtd_dN columns are returned as float.
    """
    cohort = pd.read_parquet(path)
    _check_types(cohort, _COHORT_TYPES)
    for n in HORIZONS:
        cohort[vtd_col(n)] = cohort[vtd_col(n)].astype("float64")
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
    check_cohort(cohort)
    return cohort


def load_unmasked(path=COHORT_PATH) -> pd.DataFrame:
    """The Market C source as it is, immature cells included. NOT a Cohort: for showing
    what the maturity mask removes (market_c_vtd.ipynb §1), never for estimation."""
    return pd.read_parquet(path)


def check_cohort(cohort: pd.DataFrame) -> None:
    """Raise CohortError unless vtd_dN is NA exactly when days_observed < N.

    Checks only; never masks. load_cohort is the one place the mask is applied.
    """
    missing = [c for c in ("user_id", "segment", "days_observed") if c not in cohort.columns]
    missing += [vtd_col(n) for n in HORIZONS if vtd_col(n) not in cohort.columns]
    if missing:
        raise CohortError(CohortRule.COLUMNS, f"missing columns {missing}")
    no_segment = cohort["segment"].isna()
    if no_segment.any():
        user_id = cohort.loc[no_segment, "user_id"].iloc[0]
        raise CohortError(CohortRule.SEGMENT, f"user {user_id} has no segment", user_id=user_id)
    for n in HORIZONS:
        col = vtd_col(n)
        mature = cohort["days_observed"] >= n
        is_na = cohort[col].isna()
        for rule, bad, problem in (
            (CohortRule.IMMATURE_VALUE, ~mature & ~is_na, "holds a value"),
            (CohortRule.MATURE_NA, mature & is_na, "is NA"),
        ):
            if bad.any():
                first = cohort.loc[bad].iloc[0]
                raise CohortError(
                    rule,
                    f"user {first['user_id']} {col} {problem} at days_observed "
                    f"{first['days_observed']}",
                    user_id=first["user_id"],
                    horizon=n,
                )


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
    """Load the Market A/B reference curves unchanged.

    A missing or wrongly typed column raises SourceDataError.
    """
    reference = pd.read_parquet(path)
    _check_types(reference, _REFERENCE_TYPES)
    return reference


# column -> (kind, NA allowed). kind is "str", "int" or "real" (numeric, not bool).
_COHORT_TYPES = {
    "user_id": ("str", True),  # null user_id checks are out of scope
    "segment": ("str", True),  # an NA segment is CohortRule.SEGMENT, raised by check_cohort
    **{vtd_col(n): ("real", True) for n in HORIZONS},
}
_REFERENCE_TYPES = {
    "market": ("str", False),
    "segment": ("str", False),
    "horizon_days": ("int", False),
    "ftd_count": ("int", True),
    "vtd": ("real", True),
    "value_type": ("str", True),
}


def _check_types(frame: pd.DataFrame, types: dict[str, tuple[str, bool]]) -> None:
    """Raise SourceDataError naming the first column that is missing or has the wrong type."""
    api = pd.api.types
    for column, (kind, nullable) in types.items():
        if column not in frame.columns:
            raise SourceDataError(f"column {column} is missing")
        values = frame[column]
        if kind == "str":
            ok = api.is_string_dtype(values.dtype) or values.dtype == object
            ok = ok and values.dropna().map(lambda v: isinstance(v, str)).all()
        elif kind == "int":
            ok = api.is_integer_dtype(values.dtype) and not api.is_bool_dtype(values.dtype)
        else:
            ok = api.is_numeric_dtype(values.dtype) and not api.is_bool_dtype(values.dtype)
        if not ok:
            raise SourceDataError(f"column {column} has type {values.dtype}, expected {kind}")
        if not nullable and values.isna().any():
            raise SourceDataError(f"column {column} has a null")
