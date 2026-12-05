"""Score a strategy against fixtures (B-4)."""

from collections.abc import Iterable
from enum import StrEnum

import pandas as pd

from ltv.fixtures import Fixture
from ltv.strategy import Strategy

SCORE_COLUMNS = (
    "fixture_id", "kind", "segment", "horizon", "strategy", "estimate", "source",
    "truth", "truth_n", "known_ftd_count", "abs_err", "pct_err", "outcome",
)


class Outcome(StrEnum):
    VALUED = "valued"
    ABSTAINED = "abstained"


def evaluate(strategy: Strategy, fixtures: Iterable[Fixture]) -> pd.DataFrame:
    return pd.DataFrame(columns=list(SCORE_COLUMNS))
