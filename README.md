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

Each segment is then reduced to its **points**: the matured-user count and mean VTD at each horizon. This is also one correct answer, and it is the form in which both C and the A/B curves can reach the same strategy. Any support threshold (such as production's 500 FTDs) belongs to the strategy that uses it.

### Strategy contract

Strategies are **reusable**: each one is a general method, not code for a single segment. Each strategy implements one abstract base class:

```
Input:  Evidence (segment id, the segment's own points, other markets' reference curves)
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

### Good-logic checks: two tests on real data

There is no absolute test of a good logic, so strategies are judged on **cases** whose truth is real data. A fixture has the same shape for both tests:

```
Fixture = (points as the strategy sees them,  truth for the hidden horizons)
```

One evaluator runs any strategy on any fixture and scores its output against the truth, on the hidden horizons only ([spec](docs/specs/two_tests.md)).

| Test | Strategy input | Truth | What it shows |
|---|---|---|---|
| **C backtest** | Real C with the snapshot moved back k days (`days_observed - k`) | Today's C mean, at horizons reliable today (≥ 500 FTDs) but not before the shift | Accuracy on C's own users; short to mid horizons; only the segments that reach 500 FTDs (aurora, borealis, cobalt, dune) |
| **A/B mask** | A mature A/B curve kept through some horizon; the rest hidden | The hidden points that are `observed` with ≥ 500 FTDs, never `extrapolated` ones | Accuracy at long horizons (to D360), assuming C's curves continue the way A/B's did |

Rules for fixtures:

- **Score hidden horizons only.** A backtest horizon that was already reliable before the shift is mostly the same users, and an A/B point the strategy was given is not a prediction.
- **No leak.** In an A/B mask fixture the strategy's reference excludes the whole target curve. It still sees the same segment in the other market, so the test can also judge borrowing from A/B.
- **No circular truth.** A/B `extrapolated` values were produced by Baseline itself, so they are never truth.

Limitation: ember, fjord, grove and harbor never reach 500 FTDs in C, so the C backtest says nothing about them. Their recommendation rests on the A/B mask test and on reference evidence, and the summary states this.

### What "better than baseline" means

Filling more horizons is not better on its own, because a wrong value is worse than a value left blank with a reason. Strategies are compared with Baseline on:

- **Accuracy**: error against the truth on C backtest and A/B mask fixtures.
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
src/         Cohort load, points, strategy base class + strategies, fixtures, evaluator
tests/       integrity tests, fixture tests
notebooks/   analysis notebook
ai_logs/     AI prompt record
```

## Use of AI

AI is used to discuss the logic (in code), to propose strategies and the rules behind the fixtures, and to write code. The tests and fixtures are how its output is validated. Nothing is accepted because it sounds plausible; it has to pass a check that I can read and run.
