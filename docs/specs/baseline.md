---
id: baseline
status: ready
owner: Wonbin Kim
---

# Baseline strategy: the production methodology as a Strategy

> Input changed by [two_tests.md](two_tests.md): Baseline now reads `evidence.target` (count and mean per horizon) instead of the cohort. The rules and results are unchanged, and a segment with no users abstains through the normal fewer-than-min_points rule.

## Intent
Every Market C strategy is judged against the existing production methodology (brief, "Existing methodology"), so that methodology must exist as a runnable `Strategy`.
This spec builds `Baseline` in `src/ltv/strategies/baseline.py`. It uses Market C history only and ignores the A/B reference.
After this lands, `evaluate(Baseline(), fixtures)` gives the benchmark score every later strategy has to beat.

## Shape

The brief gives the five production steps but leaves the details open. The A/B reference file settles them. Five A/B segments carry `extrapolated` rows (A/aurora, A/borealis, A/cobalt, B/aurora, B/harbor), and only one fit variant reproduces all of them, every value within 0.01: an unweighted OLS of `vtd` on `horizon_days` over **all** reliable, monotone-adjusted points, floored at 0, then a running max over the whole curve. A fit on horizon index, or on only the last 3, 4 or 5 points, does not reproduce them.

```
A/cobalt  published  10.79 13.71 16.63 19.54 22.46 25.37 28.29 31.21 34.12 37.04
          this fit   10.79 13.71 16.63 19.54 22.46 25.37 28.29 31.21 34.12 37.04
A/aurora  published  25.46 27.05 29.65 32.24   (D270 is held up by the final running max)
          this fit   25.46 27.04 29.64 32.24
```

```mermaid
flowchart LR
  EV["Evidence.cohort (segment rows only)"] --> AGG["per horizon: ftd_count, mean vtd"]
  AGG --> REL{"ftd_count >= min_ftd (500)"}
  REL -->|reliable| MON["running max over reliable points"]
  MON --> K{"reliable points >= min_points (4)"}
  K -->|yes| FIT["OLS vtd ~ horizon_days"]
  FIT --> EXT["unreliable horizons: max(0, line)"]
  EXT --> FIN["running max over whole curve"]
  K -->|no| ABS["unreliable horizons: unavailable"]
  FIN --> C["Curve (17 HorizonEstimates)"]
  ABS --> C
  MON --> C
```

```diff
  src/ltv/
    strategy.py            (unchanged: Strategy ABC, HorizonEstimate, check_curve)
+   strategies/
+     __init__.py
+     baseline.py          Baseline(Strategy): name="baseline", __init__(min_ftd=500, min_points=4)
+ tests/test_baseline.py
```

Behaviors:

- **B-1** For each horizon N, `ftd_count` is the number of the segment's users with a non-NA `vtd_dN`, and the horizon's value is their mean. A horizon is *reliable* when `ftd_count >= min_ftd`. `min_ftd` (default 500) and `min_points` (default 4) are positive ints set at construction.
- **B-2** Reliable horizons are emitted with `source="observed"`, and the value is the running max of the reliable means in horizon order. The first reliable mean is kept as is, even when negative.
- **B-3** With at least `min_points` reliable horizons, every unreliable horizon gets `max(0, a + b·N)`, where `a + b·N` is the unweighted OLS line of the B-2 values on `horizon_days`. A running max is then taken across the whole curve. These horizons have `source="c_extrapolated"`.
- **B-4** With fewer than `min_points` reliable horizons, the reliable ones are still emitted per B-2 and every other horizon is `unavailable`. Its reason names the horizon's `ftd_count` and `min_ftd`, and the reliable count and `min_points`.
- **B-5** A segment with no users in the cohort gets 17 `unavailable` estimates.
- **B-6** Baseline reads only the requested segment's cohort rows. It ignores `reference` and every other segment, never changes the evidence it is given, is deterministic, and every curve it returns passes `check_curve`.
- **B-7** Given a cohort whose reliable horizon means equal A/cobalt's or A/aurora's published observed points, Baseline returns the published extrapolated values within 0.01.

What this gives on real Market C (for orientation; AC-8 pins the fitted values):

| segment | reliable horizons | result |
|---|---|---|
| aurora | 11 (D7–D180) | fitted, D360 ≈ 74.41 |
| borealis | 10 (D7–D150) | fitted, D360 ≈ 7.11. Running max holds 4.47 while raw means fall to −3.7 from D60 |
| cobalt | 10 (D7–D150) | fitted, D360 ≈ 26.43. Running max holds 14.08 over raw −5.98 (D120) and −37.85 (D150) |
| dune | 12 (D7–D210) | fitted, D360 ≈ 58.09 |
| ember, fjord, grove, harbor | 0 | 17 × unavailable |

## Contract

`ltv.strategies.baseline.Baseline(Strategy)`

- `name = "baseline"`
- `__init__(self, min_ftd: int = 500, min_points: int = 4)`. Both are positive ints. Anything else raises `ValueError` at construction.
- `estimate(evidence: Evidence, segment: str) -> Curve`, under the Strategy contract in `core_contract.md`.

Meaning of each `HorizonEstimate` in the returned curve. Here `count(N)` and `mean(N)` are over the segment's users with non-NA `vtd_dN`, `R` is the set of reliable horizons (`count(N) >= min_ftd`) and `adj(N)` is the running max of `mean` over `R` up to N:

| case | source | value |
|---|---|---|
| N ∈ R | `observed` | `adj(N)` |
| N ∉ R, `|R| >= min_points` | `c_extrapolated` | the running max, across the whole curve in horizon order, of `adj` on R and `max(0, a + b·N)` off R, where (a, b) is the OLS fit of `adj` on `horizon_days` over R |
| N ∉ R, `|R| < min_points` | `unavailable` | None |

Reasons are free-form text, but always:
- `observed`: the `ftd_count`, the raw mean, and whether the value was lifted by the running max.
- `c_extrapolated`: the `ftd_count` below `min_ftd`, and how many reliable points the trend was fitted on.
- `unavailable`: the `ftd_count` and `min_ftd`, and that fewer than `min_points` reliable points exist. For a segment absent from the cohort, that it has no users.

Invariants

- R is always a prefix of HORIZONS, because `count(N)` never increases with N under the Cohort invariant. "Unreliable" therefore always means "after the last reliable horizon". No interpolation case exists.
- The returned curve is non-decreasing over its valued horizons whenever `|R| >= min_points`.
- The output depends only on the rows of `evidence.cohort` whose `segment` equals the argument, and on `min_ftd` and `min_points`.
- Baseline never sets `source` to `reference`, `combined` or `c_extrapolated` when `|R| < min_points`.

## Acceptance criteria
They live under each PR in the PR plan.

## Scope
In: `src/ltv/strategies/__init__.py`, `src/ltv/strategies/baseline.py`, `tests/test_baseline.py`, `docs/specs/baseline.md`
Out of scope: the backtest builder (`backtest_fixture`), which gets its own spec; any strategy that uses the A/B reference; publishing sub-threshold observed values for unfittable segments, as A/B production did (decision 1); extreme-value analysis; the segment-assignment table; the notebook; changes to `strategy.py`, `evidence.py` or `evaluate.py`.
Never touch: data/**, src/ltv/data.py, src/ltv/strategy.py, src/ltv/evidence.py, src/ltv/evaluate.py, src/ltv/fixtures.py, src/ltv/scenario/**
Change budget: per PR, below.

## Open questions
None

## PR plan

### PR 1: Baseline strategy
Base: main
Scope: src/ltv/strategies/__init__.py, src/ltv/strategies/baseline.py, tests/test_baseline.py
Budget: 350 lines
AC-1 (B-1) Given a segment with 500 users matured to D60 and 499 users matured to D90 and beyond, when Baseline() estimates it, then D7..D60 have source observed and D90 does not, and when Baseline(min_ftd=499) estimates it, D90 has source observed.
AC-2 (B-2) Given reliable means 2.0, 1.0, 3.0, -1.0 at D7..D30, when Baseline estimates the segment, then those horizons are observed with values 2.0, 2.0, 3.0, 3.0, and given reliable means -5.0, -6.0 they are -5.0, -5.0.
AC-3 (B-3) Given at least four reliable horizons, when Baseline estimates the segment, then every later horizon has source c_extrapolated and value equal to the running max of the reliable values and max(0, OLS line on horizon_days), and given reliable means all -1.0 the extrapolated values are 0.0.
AC-4 (B-4) Given a segment with exactly three reliable horizons, when Baseline estimates it, then those three are observed and the other fourteen are unavailable with a reason naming the count and the threshold, and on the real Market C data ember, fjord, grove and harbor each get 17 unavailable estimates.
AC-5 (B-5) Given a segment name with no users in the cohort, when Baseline estimates it, then all 17 estimates are unavailable and each reason says the segment has no users.
AC-6 (B-6) Given evidence with two segments and a reference frame, when the other segment's rows or the reference are changed, then the curve for the first segment is unchanged, two calls on the same evidence return equal curves, the evidence is unchanged after each call, and check_curve passes on every curve.
AC-7 (B-7) Given a cohort whose reliable means equal A/cobalt's published observed points (D7..D60), or A/aurora's (D7..D240), when Baseline estimates it, then every published extrapolated value is matched within 0.01.
AC-8 (B-3) Given the real Market C data, when Baseline estimates aurora, borealis, cobalt and dune, then D360 is 74.41, 7.11, 26.43 and 58.09 respectively (within 0.01), and D210..D360 are c_extrapolated for aurora.
AC-9 (B-1) Given Baseline(min_ftd=0), Baseline(min_points=0) or a non-int threshold, when it is constructed, then ValueError is raised.

## Verification plan
- Implementer: `uv run pytest -q tests/test_baseline.py`, then `uv run pytest -q` for the whole suite. Each AC has one test named `test_baseline__ac_<n>`. Synthetic cohorts must satisfy `check_cohort`. For AC-7, one way is a cohort of `min_ftd` identical users with `days_observed` equal to the last published observed horizon (D60 for A/cobalt, D240 for A/aurora), each carrying the published observed values. Then the reliable means equal the published points and every later horizon has 0 users.
- QA pass: with the parquet files in `data/`, run `uv run python -c "from ltv.data import load_cohort, load_reference; from ltv.evidence import Evidence; from ltv.strategies.baseline import Baseline; e = Evidence(load_cohort(), load_reference()); [print(s, [(x.horizon, x.source[:3], None if x.value is None else round(x.value, 2)) for x in Baseline().estimate(e, s)]) for s in sorted(e.cohort.segment.unique())]"`. Check the table in Shape: four fitted segments, four fully unavailable, and borealis and cobalt flat at 4.47 and 14.08 through D150.

## Decisions
- Segments with fewer than `min_points` reliable horizons emit only the reliable points and abstain on the rest (option A), because Baseline is the benchmark and publishing a mean of 5 users (C/harbor) conflicts with the 500-FTD support rule. A/B production published such values (A/grove at 113 FTDs, B/borealis D40 at 4), so Baseline is deliberately stricter than the published A/B files here (owner decision). The A/B reference publishes raw `observed` curves for segments without enough reliable horizons (A/harbor through D360 at 30 FTDs, A/grove through D120 at 38, B/borealis through D40 at 4); Baseline deliberately abstains there instead, because those curves rest on too few users to serve as a benchmark (owner decision, PR #20 review).
- The trend is an unweighted OLS of vtd on `horizon_days` over all reliable, monotone-adjusted points, because it is the only variant tested that reproduces all five A/B extrapolated curves within 0.01.
- In a fitted segment, observed horizons below `min_ftd` are replaced by the trend, not kept, because A/borealis D300 (267 FTDs) and D330 (9 FTDs) show trend values in the published file.
- Monotonicity is a running max, not isotonic (PAVA) averaging, because flat runs in the published curves (A/dune 33.46 ×4, A/harbor 56.07 ×3) fit carrying the earlier value forward. The processed A/B data cannot fully rule out PAVA. That is accepted, because the OLS reproduction holds either way.
- The threshold test is `>=`, because "threshold of 500" reads as "at least 500". No Market C cell sits at exactly 500 (the closest is borealis D180 at 496), so no current result depends on it.
- The zero floor applies to the trend value before the final running max, because that is the brief's step order (4 then 5).
- `min_ftd` and `min_points` are constructor parameters with production defaults, because `core_contract.md` already gives Baseline its own `min_ftd`, and the borealis D180 count of 496 makes threshold sensitivity worth probing.
- Baseline ignores the A/B reference, because production's method uses only the market's own history. Borrowing from A/B is for later strategies.
- Baseline lives in a new `src/ltv/strategies/` package, beside the unchanged `strategy.py` contract, because each later strategy gets its own module there.
- The backtest builder is a separate spec, because this spec is Baseline only (owner decision).
