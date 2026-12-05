"""Stub: replaced in the green commit."""

from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
COHORT_PATH = DATA_DIR / "market_c_user_level.parquet"


class SourceDataError(ValueError):
    pass


def load_cohort(path=COHORT_PATH) -> pd.DataFrame:
    return pd.read_parquet(path)
