"""Plateau: each user keeps their last observed value."""

import numpy as np
import pandas as pd

from ltv.horizons import HORIZONS, vtd_col
from ltv.scenario.base import SegmentFill

VTD_COLS = [vtd_col(n) for n in HORIZONS]


class Plateau(SegmentFill):
    """Every hidden cell holds the user's value at their last observed horizon.

    A user with no observed horizon (days_observed < 7) gets 0 everywhere, because
    cumulative VTD at FTD is 0.
    """

    name = "plateau"

    def fill(self, users: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
        out = users.copy()
        out[VTD_COLS] = out[VTD_COLS].ffill(axis=1).fillna(0.0)
        return out
