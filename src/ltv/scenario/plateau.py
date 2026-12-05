"""Plateau: each user keeps their last observed value."""

import numpy as np
import pandas as pd

from ltv.scenario.base import SegmentFill


class Plateau(SegmentFill):
    name = "plateau"

    def fill(self, users: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
        return users.copy()
