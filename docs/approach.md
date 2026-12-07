# Approach: LTV curves for a new market

Take-home assignment: recommend Market C cumulative VTD curves (D7 … D360) for eight acquisition segments, using Market C user-level data and Market A/B reference curves.

- Task: [data/ASSIGNMENT_BRIEF.md](../data/ASSIGNMENT_BRIEF.md)
- Columns: [data/DATA_DICTIONARY.md](../data/DATA_DICTIONARY.md)
- Data: [data/README.md](../data/README.md) (the parquet inputs are committed)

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

### Support rule: 500 FTDs

The brief's support threshold is applied differently to strategy input and to test truth:

| Data | Used by a strategy (backtest and final prediction) | Used as test truth |
|---|---|---|
| Markets A/B | only points with ≥ 500 FTDs (the curves were built on this rule) | only `observed` points with ≥ 500 FTDs |
| Market C | only points with ≥ 500 FTDs, the same rule as A/B | **every** horizon with at least one matured user, no FTD filter |

- **Strategies filter C** because a mean of a few hundred users or fewer is too noisy to fit a curve on. For example, fjord's raw mean is 30 at D60 and 6 at D90. The backtest applies the same filter, so it tests exactly what the final prediction does.
- **C truth is not filtered** because it is what C's users actually did, not an estimate. Leaving it out would only hide real data from the yardstick. It is the only C check for ember, fjord, grove and harbor, which never reach 500 FTDs.
- **Thin truth is weak evidence.** Each score carries the user count of its thinnest truth cell (`min_truth_n`), and a figure resting on tens of users is read as a hint, not a verdict. For example, borealis's D240 truth is +210 on 69 users, right after −33 at D210.
- The maturity mask (`days_observed >= n`) is separate and always applies.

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
- **Flat**: a reference, not a candidate. It carries the last reliable value forward, which sets the do-nothing bar for the main figure.
- **Segment candidates** (`src/ltv/strategies/`): one per segment, most using the same segment's A/B shape for C's unsupported horizons, plus a same-user variant (D6). Three were accepted under D7 (aurora, dune, ember); the others are kept with their scores in notebook 03.

### Segment assignment

A small table maps each segment to the strategy used for it, with its main figure and a reason. This table is the "recommended approach by segment" deliverable.

## 2. Checking the logic

### Integrity checks: does the code do what it claims?

Unit tests for the rules, independent of any judgement:

- the maturity mask at load
- Baseline's 500 threshold (`min_ftd`)
- monotonicity, the zero floor, and the final non-decreasing constraint
- the output contract: 17 horizons, and every `None` has a reason

### Good-logic checks: two tests on real data

There is no absolute test of a good logic, so strategies are judged on **cases** whose truth is real data. The first design filled C's unobserved cells with an invented future (scenario fixtures) and scored strategies against it. It was dropped, because a good score on it only showed agreement with the invention ([two_tests](specs/two_tests.md)). The two tests that replaced it check different halves of a strategy: the C backtest checks raw users → curve on C's own users at near horizons, and the A/B mask checks the long horizons on mature shapes.

A fixture has the same shape for both tests:

```
Fixture = (points as the strategy sees them,  truth for the hidden horizons)
```

One evaluator runs any strategy on any fixture and scores its output against the truth, on the hidden horizons only ([spec](specs/two_tests.md)).

| Test | Strategy input | Truth | What it shows |
|---|---|---|---|
| **C backtest** | Real C with the snapshot moved back k days (`days_observed - k`) | What C's users really did today, at every horizon that was below 500 FTDs before the shift (no FTD filter on the truth) | Accuracy on C's own users, for all eight segments; long horizons only on few users |
| **A/B mask** | A mature A/B curve kept through some horizon; the rest hidden | The hidden points that are `observed` with ≥ 500 FTDs, never `extrapolated` ones | Accuracy at long horizons (to D360), assuming C's curves continue the way A/B's did |

Rules for fixtures:

- **Score hidden horizons only.** A backtest horizon that was already reliable before the shift is mostly the same users, and an A/B point the strategy was given is not a prediction.
- **No leak.** In an A/B mask fixture the strategy's reference excludes the whole target curve. It still sees the same segment in the other market, so the test can also judge borrowing from A/B.
- **No circular truth.** A/B `extrapolated` values were produced by Baseline itself, so they are never truth.

Limitation: ember, fjord, grove and harbor never reach 500 FTDs in C, so a strategy cannot use their C data, and their C truth rests on 5 to 393 users. Their recommendation leans on the A/B mask test and on reference evidence, and the summary states this.

### Main figure: median WAPE per segment

The best strategy is chosen **per segment**, not one strategy for all segments. So the main figure is read one segment at a time: how far that segment's predicted curves are from the real ones, on each test.

For each predicted curve, over its hidden horizons only:

```
WAPE = Σ |estimate − truth| / Σ |truth|     how far off, as a share of the true value
bias = Σ (estimate − truth) / Σ |truth|     positive = too high
```

**The main figure is the median WAPE of a segment's curves, per test** (`by_segment` in `src/ltv/evaluate.py`). A value of 0.21 means that segment's typical hidden curve is off by 21% of its true value.

- **Lower is better, segment by segment.** For each segment, the goal is to start from Baseline's figure and find a strategy that makes it smaller. A change helps a segment when it lowers that segment's figure on one test without raising it on the other. The winning strategy and its figure go into the segment assignment table.
- **Acceptance** follows owner decision D7 in [docs/decisions.md](decisions.md): a real gain is required (C backtest at least 0.10 lower, or A/B mask lower), neither test may rise by more than 0.05, and a blank curve is not counted as a failure. The other owner decisions (D1 to D8) are recorded there too.
- **Flat is the floor.** The `Flat` strategy carries the last reliable value forward, which is the simplest possible guess. A strategy whose figure is above Flat's adds nothing for that segment.
- **What each test means for a segment.** The C backtest scores C's own users. The A/B figure uses the same segment's A and B curves, so it scores the *method* on that segment's mature shape, not C's data.
- **It has no units,** so segments can be compared. **It weights horizons by their true value,** so one horizon whose truth is near 0 cannot dominate. **No floor on the denominator:** a segment worth about 0 and predicted at 26 should score badly.
- **Abstaining does not help.** A curve with any blank horizon gets no WAPE and is counted as not scored.
- **The median over all segments** (`overall`) is shown for reference only. No segment's strategy is chosen from it.

Starting point (`notebooks/02_baseline_on_two_tests.ipynb`), median WAPE, Baseline vs Flat. The user count is the thinnest truth cell behind the figure.

| segment | C backtest (4 curves) | C truth users | A/B mask (curves) |
|---|---|---|---|
| aurora | 0.44 vs 0.15 | 615 | 0.21 vs 0.54 (10) |
| borealis | 1.14 vs 1.07 | 69 | 0.18 vs 0.55 (5) |
| cobalt | 2.86 vs 1.58 | 58 | 0.06 vs 0.31 (1) |
| dune | 0.33 vs 0.21 | 116 | 0.46 vs 0.36 (10) |
| ember | no value | 48 | 0.18 vs 0.55 (10) |
| fjord | no value | 33 | 0.41 vs 0.44 (5) |
| grove | no value | 6 | no truth |
| harbor | no value | 5 | 0.32 vs 0.60 (5) |

"No value" means the C truth exists but Baseline and Flat both leave the curve blank, because no C point reaches 500 FTDs. These curves are open for a strategy that can fill them, for example from the segment's A/B shape. With 4 overlapping curves per segment and thin truth, differences smaller than about 0.2 on the C side are noise.

Strategies are improved one change at a time by rerunning the same evaluation, so every improvement shows up as a change in a segment's figure.

### Extreme values

Extreme VTD users are not removed automatically. Their effect is quantified by comparing curves with and without the top users, and it is reported wherever it changes the conclusion. They are kept by owner decision D5 ([docs/decisions.md](decisions.md)).

## Deliverables

| Brief asks for | Where |
|---|---|
| Reproducible notebook (analysis, checks, visualisations, reasoning) | [`market_c_vtd.ipynb`](../market_c_vtd.ipynb): answer first, then the brief's six steps; every cell calls `src/ltv/report.py` or `plots.py` ([spec](specs/final_notebook.md)). Working notebooks: `notebooks/01`–`04` |
| Written summary (approach by segment, risks, assumptions) | [`SUMMARY.md`](../SUMMARY.md): one page; its headline table is generated by `Report.summary_markdown()` and checked by a test |
| Record of AI prompts | `ai_logs/` |

## Layout

```
data/        brief, data dictionary, parquet inputs
src/         Cohort load, points, strategy base class + strategies, fixtures, evaluator
tests/       integrity tests, fixture tests
notebooks/   working notebooks 01–04 (market_c_vtd.ipynb at the root is the final one)
ai_logs/     AI prompt record
```

## Use of AI

AI is used to discuss the logic (in code), to propose strategies and the rules behind the fixtures, and to write code. The tests and fixtures are how its output is validated. Nothing is accepted because it sounds plausible; it has to pass a check that I can read and run.
