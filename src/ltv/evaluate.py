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


CURVE_COLUMNS = (
    "fixture_id", "kind", "segment", "strategy", "cells", "abstained", "min_truth_n", "wape", "bias",
)
SUMMARY_COLUMNS = ("curves", "scored", "min_truth_n", "median_wape", "median_bias", "share_too_high")


def curve_scores(scores: pd.DataFrame) -> pd.DataFrame:
    """One row per predicted curve (fixture, segment, strategy) of a ScoreTable.

    Over the curve's hidden horizons:
        wape = sum |estimate - truth| / sum |truth|   (how far off, as a share of the true value)
        bias = sum (estimate - truth) / sum |truth|    (positive = too high)
    A curve with any abstained horizon, or whose truth sums to 0, gets NaN for both,
    so leaving hard horizons blank cannot lower the score. min_truth_n is the user
    count behind the curve's thinnest truth cell: a low one means a noisy yardstick.
    """
    rows = []
    keys = ["fixture_id", "kind", "segment", "strategy"]
    for key, cells in scores.groupby(keys, sort=False):
        abstained = int((cells["outcome"] == Outcome.ABSTAINED).sum())
        scale = cells["truth"].abs().sum()
        if abstained or scale == 0:
            wape = bias = float("nan")
        else:
            wape = float(cells["abs_err"].sum() / scale)
            bias = float((cells["estimate"] - cells["truth"]).sum() / scale)
        rows.append(dict(zip(keys, key)) | {
            "cells": len(cells), "abstained": abstained,
            "min_truth_n": int(cells["truth_n"].min()), "wape": wape, "bias": bias,
        })
    return pd.DataFrame(rows, columns=list(CURVE_COLUMNS))


def by_segment(curves: pd.DataFrame) -> pd.DataFrame:
    """The main figure: per (segment, kind, strategy), the median WAPE over that
    segment's scored curves. Lower is better.

    Strategies are chosen per segment, so this is the table a choice is made from.
    `curves` counts every curve, `scored` only those with a WAPE (no abstention);
    `min_truth_n` is the fewest users behind any truth cell of the group's curves;
    `share_too_high` is the share of scored curves with bias > 0.
    """
    return _summarize(curves, ["segment", "kind", "strategy"])


def overall(curves: pd.DataFrame) -> pd.DataFrame:
    """Per (kind, strategy), the median WAPE over all segments' curves. A reference
    only: no segment's strategy is chosen from it."""
    return _summarize(curves, ["kind", "strategy"])


def _summarize(curves: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    rows = {}
    for key, group in curves.groupby(keys):
        scored = group.dropna(subset=["wape"])
        rows[key] = {
            "curves": len(group),
            "scored": len(scored),
            "min_truth_n": int(group["min_truth_n"].min()),
            "median_wape": scored["wape"].median(),
            "median_bias": scored["bias"].median(),
            "share_too_high": (scored["bias"] > 0).mean() if len(scored) else float("nan"),
        }
    table = pd.DataFrame.from_dict(rows, orient="index", columns=list(SUMMARY_COLUMNS))
    table.index = pd.MultiIndex.from_tuples(table.index, names=keys)
    return table
