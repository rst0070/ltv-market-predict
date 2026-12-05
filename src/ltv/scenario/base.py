"""The scenario contract: SegmentFill, Scenario, per_segment, ScenarioNotApplicable."""

from abc import ABC, abstractmethod
from collections.abc import Mapping
from enum import StrEnum

import numpy as np
import pandas as pd


class Reason(StrEnum):
    MISSING_FILL = "missing_fill"
    UNKNOWN_SEGMENT = "unknown_segment"


class ScenarioNotApplicable(ValueError):
    def __init__(self, segment: str, reason: Reason):
        super().__init__(f"{reason}: {segment}")
        self.segment = segment
        self.reason = reason


class SegmentFill(ABC):
    name: str

    @abstractmethod
    def fill(self, users: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame: ...


class Scenario:
    def __init__(self, fills: Mapping[str, SegmentFill], seed: int):
        self.name = ""

    def __call__(self, cohort: pd.DataFrame) -> pd.DataFrame:
        return cohort.copy()


def per_segment(fills: Mapping[str, SegmentFill], seed: int) -> Scenario:
    return Scenario(fills, seed)
