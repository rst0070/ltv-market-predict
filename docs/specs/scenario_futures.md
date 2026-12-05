---
id: scenario_futures
status: draft
owner: Wonbin Kim
---

# Scenario futures: C's own pace, following A, following B

## Intent
Scenario fixtures need plausible futures for Market C's hidden cells. Inventing them (or freezing users with `Plateau`) tests strategies against made-up growth.
This spec replaces `Plateau` with two generators that reuse real growth patterns. `CPace` continues C's own recent pace. `FollowReference` continues along Market A's or B's published curve for the same segment. That gives three scenarios per segment: c_pace, follow_A and follow_B.
It supersedes B-3 (`Plateau`) of the `scenario_fills` spec (issue #15). Everything else in that spec stands.

## Shape

```mermaid
flowchart LR
  U["one segment's users"] --> F{"frontier F = last horizon with at least min_users matured"}
  F -->|"none"| NA["ScenarioNotApplicable no_frontier"]
  F --> UP["up to F: C same-user mean growth per horizon"]
  UP --> PAST{"past F: which generator"}
  PAST -->|"CPace (new)"| CP["C's recent pace per day x days"]
  PAST -->|"FollowReference A or B (new)"| FR["relative: C level at F x reference growth / reference at F. absolute: reference growth"]
  CP --> ADD["hidden cell = user's last observed value + sum of growth after it"]
  FR --> ADD
```

```diff
  src/ltv/scenario/
    base.py            + Reason: no_frontier, no_reference, nonpositive_anchor
                       + shared growth rule (frontier, same-user growth, add-growth fill)
-   plateau.py
+   c_pace.py          CPace(min_users=500)
+   follow_ref.py      FollowReference(reference, market, min_users=500, scale="relative")
  tests/
-   test_scenario_plateau.py
+   test_scenario_c_pace.py, test_scenario_follow_ref.py
~   test_scenario_contract.py   SHIPPED = [Plateau] -> the new generators, on segments where they apply
```

What it gives on real Market C (D360 truth, the scenario fixture's mean over all filled users):

| segment | min_users | F | c_pace | follow_A relative | follow_B relative | follow_A absolute | follow_B absolute |
|---|---|---|---|---|---|---|---|
| aurora | 500 | D180 | 39.91 | 69.42 | 56.37 | 44.12 | 111.71 |
| borealis | 500 | D150 | 40.25 | nonpositive_anchor | no_reference | 39.54 | no_reference |
| cobalt | 500 | D150 | -160.72 | nonpositive_anchor | no_reference | -15.77 | no_reference |
| dune | 500 | D210 | 50.15 | 38.81 | 49.50 | 38.49 | 54.28 |
| ember | 30 | D150 | 33.05 | 16.89 | 26.68 | 14.93 | 23.00 |
| fjord | 30 | D120 | 99.60 | no_reference | 123.66 | no_reference | 142.34 |
| grove | 30 | D60 | -6.41 | no_reference | no_reference | no_reference | no_reference |
| harbor | any | none | no_frontier | no_frontier | no_frontier | no_frontier | no_frontier |

Behaviors:

- **B-1** `Plateau` is removed. `ltv.scenario` ships exactly two generators, `CPace` and `FollowReference`.
- **B-2** Shared rule. F is the last horizon where at least `min_users` of the segment's users are matured. Up to F, the growth at a horizon is the same-user mean increment from the previous horizon. A hidden cell holds the user's value at their last observed horizon (0 if none) plus the segment's growth for every horizon after that, up to the cell's horizon. Known cells never change. The fill is deterministic and ignores `rng`. A segment with no F raises `ScenarioNotApplicable` with `no_frontier`.
- **B-3** `CPace`: past F, the growth is C's recent pace per day times the days between horizons. The pace is the same-user mean of `(vtd_F - vtd_G) / (F - G)`, where G is the last horizon at or before F - 90, with day 0 (value 0) when none is. A negative pace is kept.
- **B-4** `FollowReference(market)`: past F, the growth follows the segment's published curve in that market, using every published value whatever its `value_type`. With `scale="relative"` (the default) the growth is `M_F * (ref(n) - ref(prev)) / ref(F)`. With `scale="absolute"` it is `ref(n) - ref(prev)`.
- **B-5** `FollowReference` raises `ScenarioNotApplicable` with `no_reference` when the market has no curve for the segment, or the curve is NA at F or at any later horizon. With `scale="relative"` it raises `nonpositive_anchor` when `M_F <= 0` or `ref(F) <= 0`. `absolute` never raises `nonpositive_anchor`.
- **B-6** Each generator's `name` encodes the generator, `min_users`, and for `FollowReference` the market and `scale`, so different configurations never share a name. Invalid parameters raise `ValueError` at construction.
- **B-7** On real Market C, every configuration that applies to a segment is a valid fill for `scenario_fixture`, and its truth matches the Shape table.

## Contract

Notation for one segment's users. `vtd_0` is 0 for every user. `prev(n)` is the horizon before n in `HORIZONS`, and `prev(7) = 0`. `count(n)` is the number of users with a non-NA `vtd_n`.

- `F = max { n in HORIZONS : count(n) >= min_users }`. There is no F when the set is empty.
- For `n <= F`: `growth(n)` = mean, over users with non-NA `vtd_n`, of `vtd_n - vtd_prev(n)`.
- `M_F` = mean of `vtd_F` over users with non-NA `vtd_F`.
- `L(u)` = the user's last horizon with a non-NA value, or 0 if there is none.
- Hidden cell `vtd_n` of user u (`n > L(u)`): `vtd_L(u) + sum of growth(h) for h in HORIZONS with L(u) < h <= n`.

`ltv.scenario.c_pace.CPace(min_users: int = 500)`, a `SegmentFill`

- For `n > F`: `growth(n) = pace * (n - prev(n))`, where `G = max({0} ∪ {h in HORIZONS : h <= F - 90})` and `pace` = mean, over users with non-NA `vtd_F`, of `(vtd_F - vtd_G) / (F - G)`.

`ltv.scenario.follow_ref.FollowReference(reference: DataFrame, market: Literal["A", "B"], min_users: int = 500, scale: Literal["relative", "absolute"] = "relative")`, a `SegmentFill`

- `ref(n)` is the `vtd` of the `reference` row with this `market`, the users' `segment` and `horizon_days == n`, whatever its `value_type`. `ref(0)` is not used, because `F >= 7`.
- For `n > F`: `relative` gives `growth(n) = M_F * (ref(n) - ref(prev(n))) / ref(F)`, and `absolute` gives `growth(n) = ref(n) - ref(prev(n))`.
- It reads `reference` only and never mutates it. Later changes to the frame passed in do not change its output.

Parameters

- `min_users` is a positive int. `market` is `"A"` or `"B"`. `scale` is `"relative"` or `"absolute"`. Anything else raises `ValueError` at construction.
- `name` is a non-blank str. It is equal for equal parameters and different when any of generator, `min_users`, `market` or `scale` differs. The format is up to the implementer. For example: `c_pace(min_users=500)`, `follow_A(min_users=500, scale=relative)`.

Errors (`Reason` in `base.py`, the one place the names are defined)

- `no_frontier`: the segment has no F. Checked first.
- `no_reference`: `FollowReference` only. No `reference` row for (market, segment), or `ref(n)` is NA for some `n >= F`.
- `nonpositive_anchor`: `FollowReference` with `scale="relative"` only, when `M_F <= 0` or `ref(F) <= 0`. Checked after `no_reference`.

Invariants

- Everything in the `scenario_fills` contract still holds: same rows, order, index and columns, only NA cells written, all finite, no imports of `ltv.evaluate` or strategies, and no generator module imports another.
- The output does not depend on `rng`. Equal inputs give equal frames for any seed.
- The whale rule: no user is removed, capped or reweighted. Every user's known values count in `growth`, `pace` and `M_F`.

## Acceptance criteria
They live under each PR in the PR plan.

## Scope
In: `src/ltv/scenario/**`, `tests/test_scenario_*.py`, `tests/stubs.py`, `docs/specs/scenario_futures.md`, `README.md`
Out of scope: any per-segment choice of `min_users` or `scale` (the caller, e.g. the notebook, chooses and the name records it); a grid or family object that enumerates scenarios; scoring that aggregates across scenarios; the backtest builder and an A/B cut-curve fixture; any strategy; editing the `scenario_fills` spec (issue #15) or `core_contract.md`; random or user-level resampling fills.
Never touch: data/**, src/ltv/data.py, src/ltv/fixtures.py, src/ltv/evaluate.py, src/ltv/strategy.py, src/ltv/evidence.py, src/ltv/strategies/**, docs/specs/core_contract.md, docs/specs/baseline.md
Change budget: per PR, below.

## Open questions
None

## PR plan

### PR 1: Shared growth rule and CPace, Plateau removed
Base: main
Scope: src/ltv/scenario/base.py, src/ltv/scenario/c_pace.py, src/ltv/scenario/plateau.py, tests/test_scenario_c_pace.py, tests/test_scenario_plateau.py, tests/test_scenario_contract.py, tests/stubs.py
Budget: 250 lines
AC-1 (B-1) Given the shipped package, when `ltv.scenario.plateau` is imported, then `ModuleNotFoundError` is raised, and `ltv.scenario.c_pace.CPace` is importable.
AC-2 (B-2) Given one segment with users a (days 20, d7 1, d14 3, d20 4), b (days 20, d7 3, d14 5, d20 8), c (days 7, d7 2) and d (days 3), when `CPace(min_users=2)` fills it with two different seeds, then c's d14 and d20 are 4 and 6, d's d7, d14 and d20 are 2, 4 and 6, every known cell is unchanged, and both outputs are equal.
AC-3 (B-3) Given the AC-2 segment, when `CPace(min_users=2)` fills it, then a's d30 is 7.0 and d360 is 106.0 (pace 0.3 per day from day 0), and given a segment whose F is D120 with G = D30, the pace is the same-user mean of `(vtd_120 - vtd_30) / 90`.
AC-4 (B-2) Given the AC-2 segment, when `CPace(min_users=5)` fills it, then `ScenarioNotApplicable` is raised with that segment and reason `no_frontier`.
AC-5 (B-7) Given the real cohort and reference, when `per_segment` with `CPace(min_users=500)` fills aurora, borealis, cobalt and dune, then `scenario_fixture` builds without `KnownCellModified`, and D360 truth is 39.91, 40.25, -160.72 and 50.15 within 0.01.

### PR 2: FollowReference
Base: PR 1
Scope: src/ltv/scenario/base.py, src/ltv/scenario/follow_ref.py, tests/test_scenario_follow_ref.py, tests/test_scenario_contract.py, tests/stubs.py
Budget: 250 lines
AC-6 (B-4) Given the AC-2 segment and a market-A reference curve for it with `ref(n) = min(n, 60) / 5`, some rows `observed` and some `extrapolated`, when `FollowReference(reference, "A", min_users=2)` fills it, then a's d60 to d360 are 16.0, and with `scale="absolute"` they are 12.0.
AC-7 (B-5) Given the AC-2 segment, when `FollowReference` fills it with no market-A row for the segment, or with `ref(40)` NA, then `ScenarioNotApplicable` with `no_reference` is raised, and when every user's values are negated (so `M_F < 0`), then `relative` raises `nonpositive_anchor` and `absolute` returns a filled frame.
AC-8 (B-6) Given generators that differ only in class, `min_users`, `market` or `scale`, when their names are compared, then each differing pair differs and equal parameters give equal names, and `FollowReference(reference, "C")`, `scale="x"` or `min_users=0` (also for `CPace`) raises `ValueError`.
AC-9 (B-7) Given the real cohort and reference, when `FollowReference` with `min_users=500` fills the Shape-table cells that apply, then `scenario_fixture` builds without `KnownCellModified`, and D360 truth is aurora A relative 69.42, aurora B relative 56.37, dune A relative 38.81, dune B relative 49.50 and borealis A absolute 39.54, within 0.01.

## Verification plan
- Implementer: `uv run pytest -q`. Each AC has one test named `test_scenario_futures__ac_<n>`. AC-5 and AC-9 need both parquet files in `data/`. `test_scenario_fills__ac_1` (the generic contract test) keeps its name and runs over the shipped generators, each on the real segments where it applies. `test_scenario_fills__ac_4` is deleted with `Plateau`.
- QA pass: with both parquet files in `data/`, build `per_segment` scenarios for the Shape table's configurations (one `min_users` per row), pass each to `scenario_fixture`, print D90, D180 and D360 truth per segment, and check them against the Shape table. Also check that ember with `FollowReference(..., "A", min_users=100)` raises `nonpositive_anchor`: its D120 mean is -1.0.

## Decisions
- There are three futures per segment (C's own pace, follow A, follow B), and `Plateau` is dropped (owner decision), because real growth patterns are easier to defend than invented ones, and freezing every user is not a plausible future.
- The fill is a deterministic add-growth rule with no user-level resampling, because truth is a segment mean, so only the per-horizon sum of hidden cells is scored (`scenario_fills` decision). Resampling would only add seed noise.
- Growth up to F is a same-user increment, because each horizon's mean covers a different set of users, and older users are worth more at D30 (aurora 12.05 vs 7.15). The difference of two horizon means would mix that drift into growth.
- The reference is used as published, including extrapolated tails (owner decision), because it is the A/B evidence the brief supplies. aurora A (from D270), aurora B (from D240) and borealis A (from D300) therefore carry the production linear tail.
- `min_users` is a parameter with default 500, set per segment by the caller (owner decision), so ember, fjord and grove can get futures at lower support. The value is in every name, so a fixture's support level is always visible.
- `scale` is a parameter, `"relative"` by default (owner decision). "Grow by the same percentage as the reference" is undefined when C's level at F is not positive, and borealis's and cobalt's D150 means are negative because of single whales. A relative factor there (cobalt -2.28) would turn "follow A" into "move opposite to A". `absolute` ("gain what the reference gains") keeps the whale in the data and still follows the reference's direction. The caller picks it explicitly, so there is no silent fallback.
- No user is removed or capped, because a whale is data (owner decision). Whales enter through their own values and through `growth`, `pace` and `M_F`.
- The `CPace` window is about 90 days, with day 0 as its start when F < 97, because one window must hold enough growth to be stable without reaching back to the earliest days. A negative pace is kept, because it is what C's data shows.
- `c_pace` is close to Baseline's straight-line assumption, so Baseline has some advantage on that scenario. follow_A and follow_B are the counterweights, and the spread across the three is the shape uncertainty.
- `FollowReference` takes the reference at construction, because `SegmentFill.fill` receives one segment's rows only (`scenario_fills` contract).
- A and B are one generator with a `market` parameter, because they share every rule but the curve they read.
- The generic contract test runs each generator only on segments where it applies, because no single configuration applies to all eight real segments.
