"""The scenario contract: SegmentFill, Scenario, per_segment, ScenarioNotApplicable.

Only what every generator shares lives here. Each generator is its own module.
"""

import zlib
from abc import ABC, abstractmethod
from collections.abc import Mapping
from enum import StrEnum

import numpy as np
import pandas as pd


class Reason(StrEnum):
    """Why a scenario cannot be formed. ScenarioNotApplicable.reason is one of these."""

    MISSING_FILL = "missing_fill"  # a cohort segment has no SegmentFill
    UNKNOWN_SEGMENT = "unknown_segment"  # a SegmentFill names a segment not in the cohort


class ScenarioNotApplicable(ValueError):
    """A scenario's assumption cannot be formed for `segment`; `reason` says why."""

    def __init__(self, segment: str, reason: Reason):
        super().__init__(f"{reason}: {segment}")
        self.segment = segment
        self.reason = reason


class SegmentFill(ABC):
    """One generator's assumption for one segment.

    A concrete subclass sets `name` as a non-blank str class attribute, or raises
    TypeError when it is defined, the same rule Strategy enforces.
    """

    name: str

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        still_abstract = any(
            getattr(getattr(cls, m, None), "__isabstractmethod__", False)
            for m in SegmentFill.__abstractmethods__
        )
        name = getattr(cls, "name", None)
        if not still_abstract and not (isinstance(name, str) and name.strip()):
            raise TypeError(f"{cls.__qualname__} must set a non-empty str class attribute 'name'")

    @abstractmethod
    def fill(self, users: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
        """Return `users` (one segment's rows, same rows, order, index and columns)
        with every NA vtd_dN cell filled with a finite float and every other cell
        unchanged. Raise ScenarioNotApplicable if the assumption cannot be formed."""


class Scenario:
    """A `fill` for scenario_fixture: each segment's rows filled by its own SegmentFill."""

    def __init__(self, fills: Mapping[str, SegmentFill], seed: int):
        if seed < 0:
            raise ValueError(f"seed must be >= 0, got {seed}")
        self._fills = dict(fills)
        self._seed = seed
        # repr quotes each part, so a separator inside a name cannot make two names equal.
        pairs = ", ".join(f"{s!r}={self._fills[s].name!r}" for s in sorted(self._fills))
        self.name = f"per_segment(seed={seed}; {pairs})"

    def __call__(self, cohort: pd.DataFrame) -> pd.DataFrame:
        segments = set(cohort["segment"])
        missing, unknown = segments - self._fills.keys(), self._fills.keys() - segments
        if missing:
            raise ScenarioNotApplicable(min(missing), Reason.MISSING_FILL)
        if unknown:
            raise ScenarioNotApplicable(min(unknown), Reason.UNKNOWN_SEGMENT)
        positions = pd.Series(np.arange(len(cohort)))
        filled_parts, positions_parts = [], []
        for segment in sorted(segments):
            mask = (cohort["segment"] == segment).to_numpy()
            users = cohort.loc[mask].copy()
            filled_parts.append(self._fills[segment].fill(users, self._rng(segment)))
            positions_parts.append(positions[mask])
        # Concatenated by segment; sorting by input position restores the input's row order.
        filled = pd.concat(filled_parts)
        return filled.iloc[np.argsort(pd.concat(positions_parts).to_numpy(), kind="stable")]

    def _rng(self, segment: str) -> np.random.Generator:
        """A generator seeded by `seed` and the segment alone, so no segment's draws
        depend on another segment's fill."""
        return np.random.default_rng([self._seed, zlib.crc32(segment.encode())])


def per_segment(fills: Mapping[str, SegmentFill], seed: int) -> Scenario:
    """A Scenario that fills each cohort segment with fills[segment], seeded by `seed`."""
    return Scenario(fills, seed)
