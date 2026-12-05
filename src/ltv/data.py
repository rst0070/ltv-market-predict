"""The only reader of data/*.parquet, and the only place the maturity mask is applied."""

from pathlib import Path

import pandas as pd

from ltv.horizons import HORIZONS

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
COHORT_PATH = DATA_DIR / "market_c_user_level.parquet"
REFERENCE_PATH = DATA_DIR / "markets_ab_reference_curves.parquet"


class SourceDataError(ValueError):
    """The source extract breaks an assumption the Cohort relies on."""


def load_cohort(path=COHORT_PATH) -> pd.DataFrame:
    """Load Market C users as a Cohort: vtd_dN is NA exactly when days_observed < N.

    The source carries values in immature cells too, so those are masked here.
    A null in a mature cell raises SourceDataError.
    """
    cohort = pd.read_parquet(path)
    for n in HORIZONS:
        col = f"vtd_d{n}"
        mature = cohort["days_observed"] >= n
        missing = mature & cohort[col].isna()
        if missing.any():
            user = cohort.loc[missing, "user_id"].iloc[0]
            raise SourceDataError(
                f"user {user} has a null {col} at days_observed "
                f"{cohort.loc[missing, 'days_observed'].iloc[0]} (horizon {n} is mature)"
            )
        cohort[col] = cohort[col].where(mature)
    return cohort


def load_reference(path=REFERENCE_PATH) -> pd.DataFrame:
    """Load the Market A/B reference curves unchanged."""
    return pd.read_parquet(path)
