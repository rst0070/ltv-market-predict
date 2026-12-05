"""The scenario contract: SegmentFill, Scenario, per_segment, ScenarioNotApplicable.

Only what every generator shares lives here. Each generator is its own module.
"""

import zlib
from abc import ABC, abstractmethod
from collections.abc import Callable, Mapping
from enum import StrEnum

import numpy as np
import pandas as pd

from ltv.horizons import HORIZONS, vtd_col


class Reason(StrEnum):
    """Why a scenario cannot be formed. ScenarioNotApplicable.reason is one of these."""

    MISSING_FILL = "missing_fill"  # a cohort segment has no SegmentFill
    UNKNOWN_SEGMENT = "unknown_segment"  # a SegmentFill names a segment not in the cohort
    NO_FRONTIER = "no_frontier"  # no horizon has min_users matured users
    NO_REFERENCE = "no_reference"  # the reference market has no full curve for the segment from F on
    NONPOSITIVE_ANCHOR = "nonpositive_anchor"  # relative scaling with M_F <= 0 or ref(F) <= 0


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


# --- The shared growth rule (scenario_futures B-2) -------------------------------------

VTD_COLS = [vtd_col(n) for n in HORIZONS]
PREV = dict(zip(HORIZONS, (0, *HORIZONS[:-1])))  # prev(n); prev(7) = 0


def check_min_users(min_users: object) -> int:
    """Return min_users if it is a positive int, else raise ValueError."""
    if isinstance(min_users, bool) or not isinstance(min_users, int) or min_users < 1:
        raise ValueError(f"min_users must be a positive int, got {min_users!r}")
    return min_users


def vtd_at(users: pd.DataFrame, n: int) -> pd.Series:
    """Each user's vtd at horizon n; day 0 is 0 for every user."""
    return pd.Series(0.0, index=users.index) if n == 0 else users[vtd_col(n)]


def segment_of(users: pd.DataFrame) -> str:
    return str(users["segment"].iloc[0])


def frontier(users: pd.DataFrame, min_users: int) -> int | None:
    """F: the last horizon where at least min_users users are matured, or None."""
    counts = users[VTD_COLS].notna().sum()
    matured = [n for n in HORIZONS if counts[vtd_col(n)] >= min_users]
    return max(matured) if matured else None


def require_frontier(users: pd.DataFrame, min_users: int) -> int:
    """F, or ScenarioNotApplicable(no_frontier) when the segment has none."""
    f = frontier(users, min_users)
    if f is None:
        raise ScenarioNotApplicable(segment_of(users), Reason.NO_FRONTIER)
    return f


def observed_growth(users: pd.DataFrame, f: int) -> dict[int, float]:
    """growth(n) for n <= F: the same-user mean of vtd_n - vtd_prev(n), over users
    with a non-NA vtd_n."""
    growth = {}
    for n in HORIZONS:
        if n > f:
            break
        step = vtd_at(users, n) - vtd_at(users, PREV[n])
        growth[n] = float(step[users[vtd_col(n)].notna()].mean())
    return growth


def mean_at(users: pd.DataFrame, n: int) -> float:
    """M_n: the mean of vtd_n over users with a non-NA vtd_n."""
    return float(users[vtd_col(n)].mean())


def add_growth(users: pd.DataFrame, growth: Mapping[int, float]) -> pd.DataFrame:
    """Fill every hidden cell with the user's last observed value (0 if none) plus
    growth(h) for every horizon h after it, up to the cell's horizon. Known cells
    are unchanged."""
    out = users.copy()
    known = users[VTD_COLS]
    cum = np.cumsum([growth[n] for n in HORIZONS])
    cum_frame = pd.DataFrame(np.tile(cum, (len(users), 1)), index=users.index, columns=VTD_COLS)
    # At each cell: the user's last observed value and the cumulative growth at that horizon.
    last_value = known.ffill(axis=1).fillna(0.0)
    last_cum = cum_frame.where(known.notna()).ffill(axis=1).fillna(0.0)
    hidden = known.isna()
    out[VTD_COLS] = known.where(~hidden, last_value + cum_frame - last_cum)
    return out


def fill_with_growth(
    users: pd.DataFrame,
    min_users: int,
    growth_past: Callable[[pd.DataFrame, int], Mapping[int, float]],
) -> pd.DataFrame:
    """The shared rule: observed same-user growth up to F, `growth_past(users, F)`
    for every horizon after F, then add_growth. Deterministic."""
    f = require_frontier(users, min_users)
    growth = observed_growth(users, f)
    growth.update(growth_past(users, f))
    return add_growth(users, growth)
