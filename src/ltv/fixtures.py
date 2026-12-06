"""Fixtures: what a strategy sees (known) and the real truth it is scored against.

Two kinds, both with real data as truth (docs/specs/two_tests.md):

- backtest: Market C with the snapshot moved back k days; truth is what C's users
  really did today, at horizons that were below the strategy's support bar before.
- ab_mask: a mature A/B curve kept through some horizon; truth is its hidden
  observed points.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Literal

import pandas as pd

from ltv.data import check_cohort
from ltv.evidence import Evidence, Points, cohort_points
from ltv.horizons import HORIZONS, vtd_col


class FixtureError(ValueError):
    """A fixture cannot be built from the given data."""


@dataclass(frozen=True, eq=False)
class Fixture:
    id: str
    kind: Literal["backtest", "ab_mask"]
    known: Mapping[str, Evidence]  # segment -> what the strategy sees
    truth: Mapping[tuple[str, int], tuple[float, int]]  # (segment, horizon) -> (mean, count)


def backtest_fixture(
    cohort: pd.DataFrame,
    reference: pd.DataFrame,
    k: int,
    hidden_below: int = 500,
    truth_min_ftd: int = 1,
    id: str | None = None,
) -> Fixture:
    """C as it was k days ago (B-3).

    Every user's days_observed drops by k; users below 0 are dropped, and cells that
    become immature are masked. Each segment's strategy input is its shifted points
    and the whole reference. Truth is today's mean and count wherever the shifted
    count is below hidden_below (the support bar a strategy uses on C, so the cell
    was not usable then) and today's count is >= truth_min_ftd.

    The two thresholds do different jobs. hidden_below matches the 500-FTD rule
    strategies apply when predicting. truth_min_ftd defaults to 1: the truth is what
    the users really did, so no real data is left out of it. Thin truth cells are
    noisy; their count travels with them as truth_n.
    """
    if isinstance(k, bool) or not isinstance(k, int) or k < 1:
        raise ValueError(f"k must be a positive int, got {k!r}")
    check_cohort(cohort)
    shifted = cohort.copy()
    shifted["days_observed"] = shifted["days_observed"] - k
    shifted = shifted.loc[shifted["days_observed"] >= 0].reset_index(drop=True)
    for n in HORIZONS:
        shifted[vtd_col(n)] = shifted[vtd_col(n)].where(shifted["days_observed"] >= n)
    check_cohort(shifted)

    reference = reference.copy()
    known, truth = {}, {}
    for segment in sorted(cohort["segment"].unique()):
        today, before = cohort_points(cohort, segment), cohort_points(shifted, segment)
        known[segment] = Evidence(segment, before, reference)
        for n, count, mean, count_before in zip(HORIZONS, today.ftd_count, today.mean, before.ftd_count):
            if count >= truth_min_ftd and count_before < hidden_below:
                truth[(segment, n)] = (mean, count)
    return Fixture(
        id=id or f"backtest_k{k}",
        kind="backtest",
        known=MappingProxyType(known),
        truth=MappingProxyType(truth),
    )


def ab_mask_fixture(
    reference: pd.DataFrame,
    market: str,
    segment: str,
    last_known: int,
    truth_min_ftd: int = 500,
    id: str | None = None,
) -> Fixture:
    """An A/B curve with everything after last_known hidden (B-4).

    The strategy sees the curve's points through last_known (each must be observed
    with a value) and count 0 after it, and a reference without any row of this
    (market, segment). Truth is every hidden horizon that is observed with
    ftd_count >= truth_min_ftd; extrapolated values are never truth.
    """
    if last_known not in HORIZONS:
        raise FixtureError(f"last_known {last_known!r} is not a horizon in {HORIZONS}")
    is_target = (reference["market"] == market) & (reference["segment"] == segment)
    curve = reference.loc[is_target].set_index("horizon_days")
    if sorted(curve.index) != list(HORIZONS):
        raise FixtureError(f"no curve with all {len(HORIZONS)} horizons for {market}/{segment}")

    counts, means, truth = [], [], {}
    for n in HORIZONS:
        row = curve.loc[n]
        observed = row["value_type"] == "observed" and pd.notna(row["vtd"])
        if n <= last_known:
            if not observed:
                kind = "no value" if pd.isna(row["vtd"]) else row["value_type"]
                raise FixtureError(f"{market}/{segment} D{n} is kept but is {kind}, not an observed value")
            counts.append(int(row["ftd_count"]))
            means.append(float(row["vtd"]))
        else:
            counts.append(0)
            means.append(None)
            if observed and pd.notna(row["ftd_count"]) and row["ftd_count"] >= truth_min_ftd:
                truth[(segment, n)] = (float(row["vtd"]), int(row["ftd_count"]))
    if not truth:
        raise FixtureError(
            f"{market}/{segment} has no truth after D{last_known}: "
            f"no hidden observed point with ftd_count >= {truth_min_ftd}"
        )

    others = reference.loc[~is_target].copy()
    evidence = Evidence(segment, Points(tuple(counts), tuple(means)), others)
    return Fixture(
        id=id or f"ab_mask_{market}_{segment}_d{last_known}",
        kind="ab_mask",
        known=MappingProxyType({segment: evidence}),
        truth=MappingProxyType(truth),
    )


def ab_mask_fixtures(
    reference: pd.DataFrame,
    last_known_options: Iterable[int],
    truth_min_ftd: int = 500,
) -> list[Fixture]:
    """Every (market, segment, last_known) that ab_mask_fixture can build (B-5), in
    last_known order, then market and segment order. Combinations it rejects are skipped."""
    pairs = reference[["market", "segment"]].drop_duplicates().sort_values(["market", "segment"])
    fixtures = []
    for last_known in last_known_options:
        for market, segment in pairs.itertuples(index=False):
            try:
                fixtures.append(ab_mask_fixture(reference, market, segment, last_known, truth_min_ftd))
            except FixtureError:
                continue
    return fixtures
