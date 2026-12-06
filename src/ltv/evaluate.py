"""Score a strategy against fixtures (B-4)."""

import copy
from collections.abc import Iterable
from enum import StrEnum

import pandas as pd

from ltv.fixtures import Fixture
from ltv.horizons import HORIZONS
from ltv.strategy import HorizonEstimate, Strategy, check_curve

SCORE_COLUMNS = (
    "fixture_id", "kind", "segment", "horizon", "strategy", "estimate", "source",
    "truth", "truth_n", "known_ftd_count", "abs_err", "pct_err", "outcome",
)


class Outcome(StrEnum):
    VALUED = "valued"
    ABSTAINED = "abstained"


class DuplicateFixtureId(ValueError):
    """Two or more fixtures share an id. `ids` is the sorted list of duplicated ids."""

    def __init__(self, ids: list[str]):
        super().__init__(f"duplicate fixture ids: {ids}")
        self.ids = ids


def evaluate(strategy: Strategy, fixtures: Iterable[Fixture]) -> pd.DataFrame:
    """Run `strategy` on every segment of every fixture's truth and score it.

    Returns a ScoreTable: one row per (fixture, segment, horizon) in the fixture's
    truth, with columns SCORE_COLUMNS. Truth holds only the hidden horizons, so
    nothing the strategy was given is scored. Each estimate call gets its own deep
    copy of the segment's evidence, so in-place changes reach no other call, the
    fixture or the caller. known_ftd_count is the count in that evidence's points. Every curve goes through check_curve first, and a ContractError
    fails the whole run. Abstentions are rows with outcome ABSTAINED and NA errors.
    Duplicate fixture ids raise DuplicateFixtureId before any strategy call.
    """
    fixtures = list(fixtures)
    ids = [fixture.id for fixture in fixtures]
    duplicated = sorted({i for i in ids if ids.count(i) > 1})
    if duplicated:
        raise DuplicateFixtureId(duplicated)
    rows = []
    for fixture in fixtures:
        for segment in sorted({segment for segment, _ in fixture.truth}):
            evidence = fixture.known[segment]
            curve = strategy.estimate(copy.deepcopy(evidence))
            check_curve(curve)
            by_horizon = {e.horizon: e for e in curve}
            known_counts = dict(zip(HORIZONS, evidence.target.ftd_count))
            horizons = sorted(n for s, n in fixture.truth if s == segment)
            for n in horizons:
                truth, truth_n = fixture.truth[(segment, n)]
                rows.append(
                    _score(by_horizon[n], truth)
                    | {
                        "fixture_id": fixture.id,
                        "kind": fixture.kind,
                        "segment": segment,
                        "horizon": n,
                        "strategy": strategy.name,
                        "truth": truth,
                        "truth_n": truth_n,
                        "known_ftd_count": known_counts[n],
                    }
                )
    return pd.DataFrame(rows, columns=list(SCORE_COLUMNS))


def _score(estimate: HorizonEstimate, truth: float) -> dict:
    nan = float("nan")
    if estimate.value is None:
        return {"estimate": nan, "source": estimate.source, "abs_err": nan,
                "pct_err": nan, "outcome": Outcome.ABSTAINED}
    abs_err = abs(float(estimate.value) - truth)
    return {
        "estimate": float(estimate.value),
        "source": estimate.source,
        "abs_err": abs_err,
        "pct_err": abs_err / abs(truth) if truth != 0 else nan,
        "outcome": Outcome.VALUED,
    }
