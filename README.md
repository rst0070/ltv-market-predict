# LTV curves for a new market

Take-home assignment: recommend Market C cumulative VTD curves (D7 … D360) for eight acquisition segments, using Market C user-level data and Market A/B reference curves.

- Task: [data/ASSIGNMENT_BRIEF.md](data/ASSIGNMENT_BRIEF.md)
- Columns: [data/DATA_DICTIONARY.md](data/DATA_DICTIONARY.md)
- Data setup: [data/README.md](data/README.md) (parquet files are not in git)

## Approach

This is not a modelling exercise. The goal is a simple, defensible recommendation that can be explained.

The working method is to **express the estimation logic as code** and discuss it with an AI assistant through that code. Every claim about the logic should come from something that can run: a test, a fixture, or a metric. Opinion alone doesn't count.

The work splits into two questions:

1. **How is the logic expressed?** As reusable strategies behind one contract.
2. **How is the logic checked?** By integrity tests (does the code do what it says?) and fixture-based evaluation (is it a good logic?).

## 1. Expressing the logic

### Shared preparation (not part of any strategy)

Loading Market C produces a **Cohort**: user-level data where every immature cell (`days_observed < n`) is masked to NA.

- The source carries a plausible-looking value in every immature cell, and only `days_observed` tells them apart. Masking at load removes this trap once, so "NA" means "not observed yet" everywhere after loading.
- This step has one correct answer, so it is written once and heavily tested.

Nothing else is shared. Per-cell counts, means and any support threshold (such as production's 500 FTDs) belong to the strategy that uses them.

### Strategy contract

Strategies are **reusable**: each one is a general method, not code for a single segment. Each strategy implements one abstract base class:

```
Input:  Evidence (Market C Cohort, Market A/B reference curves), segment id
Output: 17 HorizonEstimates, one per horizon
```

```python
@dataclass
class HorizonEstimate:
    horizon: int            # 7, 14, ..., 360
    value: float | None     # None = deliberately left unavailable
    source: str             # observed | c_extrapolated | reference | combined | unavailable
    reason: str             # why this value / why no value
```

Every value records where it came from, and every missing value records why. This makes the brief's "explain each recommended value" requirement something a test can check.

### Strategies

- **Baseline**: the existing production methodology from the brief. Reliable observed points, then a monotonicity constraint, then a linear trend (only with ≥ 4 reliable points), extrapolation floored at 0, then a final non-decreasing constraint. It is both a candidate and the benchmark every other strategy must beat.
- **Further strategies** (for example, using A/B curve shapes for C's unsupported horizons) are added as the evidence suggests.

### Segment assignment

A small table maps each segment to the strategy used for it, with a reason. This table is the "recommended approach by segment" deliverable.

## 2. Checking the logic

### Integrity checks: does the code do what it claims?

Unit tests for the rules, independent of any judgement:

- the maturity mask at load
- Baseline's 500 threshold (`min_ftd`)
- monotonicity, the zero floor, and the final non-decreasing constraint
- the output contract: 17 horizons, and every `None` has a reason

### Good-logic checks: fixture-based evaluation

There is no absolute test of a good logic, so strategies are judged on **cases**. A fixture has the same shape whatever its source:

```
Fixture = (Market C data as the strategy sees it,  truth for the hidden part)
```

One evaluator runs any strategy on any fixture and scores its output against the truth.

| Fixture type | Known part (strategy input) | Truth | What it shows |
|---|---|---|---|
| **Backtest** | Real C with the snapshot moved back k days (`days_observed - k`) | Real C as observed today, at horizons reliable today | Accuracy on real data, mostly short to mid horizons |
| **Scenario** | Real C exactly as it is today | Unknown cells (`days_observed < n`) filled at user level with a future that reuses a real growth pattern | Robustness to how the curve continues past C's data; long horizons |

Rules for fixtures:

- **The known part is untouched.** A codebase-level test checks that every cell with `days_observed >= n` in a scenario fixture is identical to the real Market C data. Only the unknown cells are filled.
- **Fill at user level.** Each hidden cell is the user's own last observed value plus the segment's growth after it. The true curve is then the mean over all users, so whales, negative values and the user mix stay in it. No user is removed or capped.
- **Real growth patterns, not invented ones.** Up to the last horizon with enough matured users, growth is C's own observed same-user growth. Past it, each segment has three futures ([spec](docs/specs/scenario_futures.md)):
  - **c_pace**: C keeps its own recent pace;
  - **follow_A**: C follows Market A's published curve for the segment;
  - **follow_B**: C follows Market B's.

  A future that the evidence cannot support (no matching reference curve, or too few matured users) is not built, and the reason is recorded.
- **Three futures per segment.** One future would favour whichever strategy matches its assumptions (c_pace is close to Baseline's straight line, and follow_A and follow_B are close to reference-borrowing strategies). A strategy should hold up across all three, and the spread across them is reported as uncertainty.

### What "better than baseline" means

Filling more horizons is not better on its own, because a wrong value is worse than a value left blank with a reason. Strategies are compared with Baseline on:

- **Accuracy**: error against the truth on backtest and scenario fixtures.
- **Behaviour**: the share of cases handled correctly, including correct abstention (`None` with a reason).

Strategies are improved one change at a time by rerunning the same evaluation, so every improvement shows up as a measured change.

### Extreme values

Extreme VTD users are not removed automatically. Their effect is quantified by comparing curves with and without the top users, and it is reported wherever it changes the conclusion.

## Deliverables

| Brief asks for | Where |
|---|---|
| Reproducible notebook (analysis, checks, visualisations, reasoning) | `notebooks/`: thin; imports `src/`, runs strategies and evaluation, plots, explains |
| Written summary (approach by segment, risks, assumptions) | Summary document, built from the segment assignment table and evaluation results |
| Record of AI prompts | `ai_logs/` |

## Layout

```
data/        brief, data dictionary, parquet inputs (not in git)
src/         Cohort load, strategy base class + strategies, fixtures, evaluator
tests/       integrity tests, fixture guard tests
notebooks/   analysis notebook
ai_logs/     AI prompt record
```

## Use of AI

AI is used to discuss the logic (in code), to propose strategies and the rules behind scenario fixtures, and to write code. The tests and fixtures are how its output is validated. Nothing is accepted because it sounds plausible; it has to pass a check that I can read and run.
