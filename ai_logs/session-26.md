## Session 26: 2026-12-06T06:38 UTC (02be62ac)

### Me (2026-12-06T06:38:05)

I'm gonna change the direction of this project. deeply read @README.md , @data/ to understand the project.

I was thinking to make scenarios that fills blank of market C, and test VTD predict strategy on it.
but i think it is less persuasive for making it as good prediction.

so now im thinking to test only by
- backtest (on C - user VTD - to curve)
- market A/B - from trusted curve to future curve (by masking some curve)
and drop others

and also about the making strategy itself, i think its better to start with baseline. then i watch how it works on the test, and adjust it.

as i understand baseline works like (core)
1. from per user data (mature user), it makes VTD curve points
2. for the dates not having mature users, based on the mature point, fit linear to expect the points

so basically baseline works for the two tests

### Claude (2026-12-06T06:38:13)

Now let me look at the actual data shape, since what each test can reach depends on it.

### Claude (2026-12-06T06:38:56)

I've read the README, the brief, the data dictionary, all of `src/`, and checked what the data actually covers. Your description of Baseline is right. Three points change how the two tests work, so I'd settle them before writing any code.

## Baseline: your reading is right, plus a few details that matter

`src/ltv/strategies/baseline.py` does this:

1. For each horizon n, take the mean VTD of users with `days_observed >= n`. A point counts as reliable only when it has at least 500 users.
2. Take a running max over the reliable points.
3. If there are at least 4 reliable points, fit an OLS line through **all** of them, from D7 up. Fewer than 4 means every later horizon is left unavailable.
4. Fill each later horizon with `max(0, line)`, then take a running max over the whole curve.

The detail in step 3 is the one to watch. An LTV curve is usually concave, so a straight line through every point from D7 rises faster at the right end than the curve does. I'd expect Baseline to **overshoot at long horizons**. That's a guess for now; the A/B test is what can confirm or reject it.

## How far each test reaches, given the data

Matured users per segment and horizon in C (✓ = at least 500):

| segment | last ✓ horizon | Baseline output |
|---|---|---|
| aurora | D180 (615) | extrapolates D210+ |
| borealis | D150 (496 at D180) | extrapolates D180+ |
| cobalt | D120 | extrapolates D150+ |
| dune | D240 | extrapolates D270+ |
| ember / fjord / grove / harbor | **never** (393 / 350 / 70 / 19 users at most) | **all 17 horizons unavailable** |

**1. The C backtest only covers 4 of the 8 segments, and only short to mid horizons.**
- Truth has to be reliable today, so it stops at D120 to D240.
- Ember, fjord, grove and harbor have no truth at any horizon, so Baseline is never tested on them.
- Dropping the scenarios means half the segments get no test from C at all. That's a fair trade, but it should go in the summary as a stated limitation.

**2. Baseline can't run on the A/B test as it is now coded.**
- Baseline reads a user-level Cohort. A/B only has aggregated curves.
- Baseline only ever uses the matured-user count and the mean at each horizon, though. If its core is split out as `(count, mean) per horizon → Curve`, the same logic serves both tests:

```
C users ──aggregate──┐
                     ├──► counts + means per horizon ──► Baseline core ──► Curve
A/B curve ──mask─────┘
```

- On the A/B side, "masking" means: keep the first k horizons as reliable, then hide the rest.

**3. A/B truth must be observed values with at least 500 FTDs, nothing else.**
- The A/B `extrapolated` values were produced by this same Baseline. Scoring against them would score Baseline against itself.
- Curves with a long run of observed points (at least 500 FTDs):
  - **Full D360:** A dune, ember, iris; B dune, ember, fjord, iris, juniper.
  - **Shorter runs:** A aurora (to D240), A borealis (D270), B aurora (D210), B harbor (D270).
- That gives about 12 curves, and **this is the only test that reaches D240 to D360.**
- Its assumption is that C's curves continue the way A/B's did. Say that explicitly.

## Two design rules for both tests

- **Score only the horizons that were hidden.** In a C backtest shifted back k days, D30 mostly contains the same users as today's D30, so scoring it would be close to free. Score only horizons that were unreliable in the shifted view and are reliable today. On A/B, score only the masked horizons.
- **The A/B test can later check reference-based strategies too, not only Baseline.** For example, hide A dune after D90 and fill it using B dune's shape. That tests brief item 3 (do A/B curves help with unsupported C horizons?) on real data, so you get that evidence without any scenarios.

## What would be dropped

- `src/ltv/scenario/`
- `scenario_fixture` and the guard in `fixtures.py`
- `tests/test_scenario_*.py` and the scenario part of `tests/test_fixtures.py`
- `notebooks/02_baseline_on_scenarios.ipynb`
- `docs/specs/scenario_futures.md`
- the scenario parts of the README

`Fixture` would become two kinds, `backtest` and `ab_mask`, each holding the strategy's input plus the truth for its hidden horizons.

Before I delete anything: do you agree with splitting Baseline's core out to `counts + means → Curve` so it can run on both tests? If so, I'll start with the README and spec changes, then the removal, then the two fixture builders.

### Me (2026-12-06T06:40:50)

explain in 3 sentences for the baseline problem
- what is the issue
- what is the solution
- what is the next step for that

### Claude (2026-12-06T06:40:52)

Baseline reads user-level Market C data, but Markets A and B only have aggregated curves, so the A/B masking test can't run it as coded. The fix is to split out Baseline's core as a function from matured-user count and mean per horizon to a Curve, since that's all it uses, and feed it from either C's users or a masked A/B curve. The next step is to write a test that runs that core on a small hand-made count-and-mean table, then refactor `baseline.py` until the test passes and the existing Baseline tests still pass.

### Me (2026-12-06T06:44:19)

okay so its not the big problem - just current code of baseline is not fitting with testing, not about logic's problem.

including that explain requried change again

### Claude (2026-12-06T06:44:28)

Yes. Baseline's logic stays the same; only the shape of its input changes so that both tests can call it. Whether the logic is any good is a separate question, and the two tests will measure it. My guess that the straight line overshoots at long horizons is one thing they will check.

## Required changes

**1. Docs**
- Update the README: remove the scenario fixtures and describe the two tests, the C backtest and the A/B mask test.
- Delete `docs/specs/scenario_futures.md`.

**2. Remove the scenario code**
- `src/ltv/scenario/`
- `scenario_fixture` and its guard in `fixtures.py`
- `tests/test_scenario_*.py` and the scenario part of `tests/test_fixtures.py`
- `notebooks/02_baseline_on_scenarios.ipynb`

**3. Split out Baseline's core (code shape only)**
- The core becomes a function from matured-user count and mean per horizon to a Curve, with the same rules: 500 threshold, running max, OLS on 4 or more points, floor at 0, final running max.
- `Baseline.estimate` becomes: aggregate C's users, then call the core.
- The existing Baseline tests must still pass unchanged. That shows the refactor changed no behaviour.

**4. Fixtures: two kinds**
- **`backtest`**:
  - Input: C with `days_observed - k`.
  - Truth: today's C means, only at horizons that are reliable today but were not reliable in the shifted view.
- **`ab_mask`**:
  - Input: an A/B curve with only its first k horizons kept.
  - Truth: only the hidden horizons that are `observed` with at least 500 FTDs. Never `extrapolated` values, because those were made by Baseline itself.

**5. Evaluator**
- `evaluate.py` currently reads `fixture.known.cohort` to fill `known_ftd_count`. That count needs to come from each fixture's own input, so the evaluator works for both kinds.

**6. Notebook**
- Run Baseline on both fixture kinds and report error by segment and horizon. That result is the starting point for changing the strategy.

I'd do these in order, 1 → 6, with tests written first for steps 3 to 5.

### Me (2026-12-06T06:44:53)

go ahead

### Claude (2026-12-06T06:46:14)

Notebook 01 doesn't touch any of the code being changed, and A/B `ftd_count` never increases with horizon. Let me check the remaining tests that might depend on the contract.

### Claude (2026-12-06T06:46:40)

Now the README sections that describe scenarios.

### Claude (2026-12-06T06:46:54)

Step 2, removing the scenario code. I'll also add a note to the old core-contract spec that points to the new one.

### Claude (2026-12-06T06:46:59)

Step 3, tests first: `Points`, `cohort_points`, and Baseline on the new input.

### Claude (2026-12-06T06:47:26)

Now the code: `evidence.py`, the strategy signature, and Baseline.

### Claude (2026-12-06T06:47:38)

Baseline: same rules, now reading counts and means from `evidence.target`.

### Claude (2026-12-06T06:47:47)

Baseline tests pass, including the real-data D360 pins, so its behaviour is unchanged. Steps 4 and 5: fixture and evaluator tests first, then a rewrite of the stubs.

### Claude (2026-12-06T06:48:44)

That id-parsing line in the last test is unreadable. I'll replace it with a plain parse.

### Claude (2026-12-06T06:49:09)

Red as expected, because the builders don't exist yet. Now `fixtures.py`:

### Claude (2026-12-06T06:49:27)

Now the evaluator: it reads each segment's evidence from `fixture.known`, and `known_ftd_count` from those points.

### Claude (2026-12-06T06:49:52)

Baseline runs on both tests. Before the notebook, a quick look at how notebook 01 is written so 02 matches its style.

### Claude (2026-12-06T06:49:58)

The notebook needs charts, so I'll load the dataviz skill first.

### Claude (2026-12-06T06:50:44)

I wrote the reading text before the notebook ran, so I'll check each claim against the executed outputs and look at the charts.

### Claude (2026-12-06T06:50:55)

Both charts render cleanly and support the readings. Three statements in the text overstate the numbers, so I'll correct them and re-run the notebook:

### Claude (2026-12-06T06:51:24)

The project now has the two tests, Baseline runs on both, and the first results are in `notebooks/02_baseline_on_two_tests.ipynb`. All 78 tests pass. Nothing is committed yet, and the work is still on `feat/explore-notebook`.

## What changed

1. **Docs**
   - The README now describes the two tests instead of scenarios.
   - New spec: `docs/specs/two_tests.md`.
   - `scenario_futures.md` is removed. `core_contract.md` and `baseline.md` each get a short note pointing to the new spec.
2. **Removed**: all scenario code, its tests, and the old notebook 02.
3. **Baseline input**
   - Baseline now reads each segment's **points**: the matured-user count and mean at every horizon. C users and A/B curves can both be turned into points.
   - All existing Baseline tests pass unchanged, including the real-data D360 pins, so it gives the same results as before.
   - One decision I made without asking: a strategy now gets one segment's points, not the user-level data. A future strategy that needs individual users, such as trimming extreme users, could then only be tested on the C backtest. The spec records this.
4. **Fixtures**
   - `backtest_fixture(cohort, reference, k)` moves C's snapshot back k days.
   - `ab_mask_fixture` / `ab_mask_fixtures` keep an A/B curve up to a cutoff and hide the rest.
   - Only hidden horizons are scored. A/B `extrapolated` values are never used as truth. In an A/B fixture, the strategy cannot see any part of the curve it is predicting.
5. **Evaluator**: the matured-user count per horizon now comes from each fixture's own points.
6. **Notebook 02**
   - C backtest: k = 30, 60, 90, 120 days, 41 cells.
   - A/B mask: 61 fixtures from 13 curves, 480 cells.

## What the tests show about Baseline

- **Too high when the line is fitted on the early, steep part of the curve.** This confirms the guess from earlier.
  - C backtest: aurora is up to 96% too high, dune up to 39%.
  - A/B, keeping only up to D30: +22% median error, too high on 80% of cells.
- **It can't follow a falling curve.** Borealis and cobalt drop after their peak in C (cobalt to −37.9 at D150). The running max holds Baseline's value at the peak and the line keeps rising, so it moves further from the truth.
- **Long horizons, D300 to D360 (A/B only):** about +15 to +22% too high. The direction depends on the segment: A/dune is 39 to 90% too high, B/harbor 16 to 63% too low.

Three caveats, also written in the notebook:
- The A/B curves were already smoothed by production, so that test is easier on Baseline than C would be.
- The fixtures overlap: the same horizon is scored from several k, and the same A/B curve at several cutoffs. So they are not independent cases.
- For borealis and cobalt the truth is near or below zero, so the absolute error is more meaningful than the percentage.

Should I commit this on a new branch (for example `feat/two-tests`)? The first thing to try next is fitting the line on only the later reliable points instead of all of them.

### Me (2026-12-06T06:52:17)

commit in this branch

### Claude (2026-12-06T06:52:23)

I committed everything on `feat/explore-notebook` as `93a4581` ("feat(tests): replace scenario fixtures with C backtest and A/B mask tests"), and the working tree is clean. That one commit covers the README and specs, the removed scenario code, the Baseline input change, the two fixture builders, the evaluator change, the tests and notebook 02. I haven't pushed it.

### Me (2026-12-06T07:04:54)

with current version, '/Users/rst/workspace/ltv-market-predict/notebooks/02_baseline_on_two_tests.ipynb' how the error is calculated? jut L2 error?

### Claude (2026-12-06T07:05:03)

No, there's no L2 (squared) error anywhere. Every error is computed per cell (one fixture, segment and horizon), and the summaries take the median.

**Per cell**

| Column | Formula | Where |
|---|---|---|
| `abs_err` | `abs(estimate − truth)` | `src/ltv/evaluate.py` (`_score`) |
| `pct_err` | `abs_err / abs(truth)`, NA when truth is 0 | `src/ltv/evaluate.py` |
| `err` | `estimate − truth` (signed: positive means too high) | notebook, section 1 |
| `pct` | `err / abs(truth)` (signed, relative) | notebook, section 1 |

`truth` is the raw mean at that horizon: today's C mean for the backtest, the published A/B value for the mask test.

**How the notebook summarises**

- **C backtest table:** the raw signed `err` in VTD units for each segment, horizon and k. Nothing is averaged.
- **A/B summary by `last_known`:** median of `pct` (signed), median of `abs(pct)`, and the share of cells where `err > 0`.
- **A/B chart and the per-curve table:** median of `pct`, grouped by hidden horizon or by curve.

**What this choice means**

- The median keeps a few extreme cells from dominating, but it says nothing about how large the worst misses are. An L2/RMSE summary would weight those heavily.
- Every cell counts equally. There's no weighting by `truth_n`, and the overlapping cells (the same horizon scored from several k or cutoffs) each count again.
- `pct` is unreliable when the truth is near 0. That's why the notebook says to read borealis and cobalt by the absolute error.

If you want one number per strategy to compare the next changes against, I'd suggest median absolute `pct` per test, alongside the signed median to show the direction. You could also add RMSE in VTD units if large misses matter more to you.

### Me (2026-12-06T07:07:59)

I think one of the issue of current one is that there no one strong number that shows how the predict curve different from truth curve. i wanna have one so that can review the approach in fast pace.

deeply investigate it, and lets discuss for that.
and report in /brief-report

### Claude (2026-12-06T07:08:29)

- **Issue:** The notebook has no single score because it only takes medians of per-cell errors, and per-cell `abs(err)/abs(truth)` blows up wherever the truth is near zero (on borealis, whose truth is about −3.7, it reads 3 to 8).
- **Solution:** Score each hidden curve once with WAPE (the sum of absolute errors divided by the sum of |truth| over its hidden horizons), then take the median across curves for each test: for Baseline that gives a stable 0.21 on the A/B mask test (90% interval 0.18–0.27, 61 curves) but an unstable 1.04 on the C backtest (0.42–2.2, 16 curves), because borealis and cobalt have truth near zero.
- **Next step:** Need your call: should the C backtest keep |truth| as the denominator, or use a floor such as the segment's peak observed VTD so the near-zero segments don't dominate? After that, I'll add the metric to `evaluate.py` and to the notebook.

### Me (2026-12-06T07:10:54)

explain your approach with persuasive reason - the figure should be the standard to show how much is bad or good to be prediction

### Claude (2026-12-06T07:11:40)

I'd use **one number per test: WAPE per hidden curve, with the median taken across curves.** It should always be shown next to the same number for a "do nothing" prediction, which is the bar a strategy has to clear. I've changed my mind on the open question: the denominator should stay |truth|, with no floor (reason in section 3).

## 1. What the number is

For each predicted curve (one fixture and one segment), using only its hidden horizons:

```
WAPE = Σ |estimate − truth|  /  Σ |truth|
```

It answers: **how much of the curve's real value did the prediction get wrong?** A WAPE of 0.21 means the hidden part of the curve was off by 21% of its true value.

## 2. Why this number and not the alternatives

| Candidate | Problem |
|---|---|
| RMSE / L2, in VTD units | You can't compare segments: an error of 10 is huge for borealis (value about 4) and small for dune (about 40). High-value segments dominate the score. |
| Mean of per-cell % errors (MAPE) | One horizon with truth near 0 blows the score up, and every horizon counts the same whatever its value. |
| D360 error only | One noisy point, and the rest of the curve is ignored. |
| **WAPE per curve** | Has no units, so A, B and C segments can be compared. It gives one score per curve, which matches the deliverable (one curve per segment). Horizons count by the size of their value, which is what matters for money. It can be read in plain words. |

The median across curves treats each curve as one prediction case, so one segment can't dominate the result.

## 3. Why the denominator stays |truth|

Borealis's truth is about −3.7, and Baseline predicts up to 26, so its WAPE is about 4. That isn't a flaw in the measure. It is the honest verdict: Baseline would value a segment that is worth nothing at 26 per user. A floor on the denominator would hide exactly the kind of mistake the brief cares most about.

## 4. Why a "do nothing" bar makes it a standard

A WAPE alone doesn't tell you whether 0.21 is good. So I scored a **flat** prediction too: carry the last reliable value forward, as if the curve stopped growing. That's the simplest possible guess. A strategy that can't beat it isn't adding anything.

| Test | Curves | Baseline WAPE | Flat WAPE | Curves where Baseline beats flat |
|---|---|---|---|---|
| A/B mask | 61 | **0.21** | 0.52 | 87% |
| C backtest | 16 | **1.04** | 0.63 | **12%** |

Per C segment (median WAPE, Baseline vs flat):

| Segment | Baseline | Flat |
|---|---|---|
| aurora | 0.44 | 0.15 |
| borealis | 3.92 | 2.65 |
| cobalt | 1.97 | 1.50 |
| dune | 0.15 | 0.14 |

On C, **Baseline is worse than carrying the last value forward in all four segments**, while on A/B it is about 2.5× better. The two numbers together show what the scattered tables in notebook 02 never made clear: Baseline's rising line works on the smoothed, still-growing A/B curves and fails on C, whose curves flatten or fall. This is the kind of quick read you were asking for.

## 5. Limits to keep in mind

- The C backtest has only 16 curves from 4 segments, and they overlap across k, so its median is uncertain (90% interval 1.27–1.93 for the ratio of Baseline's error to flat's).
- The A/B curves were already smoothed by production, so the A/B number is kinder to any strategy than real C data would be.
- The signed version of the same measure, `Σ(estimate − truth) / Σ|truth|`, should sit next to WAPE to show whether a strategy is too high or too low.

**Next step:** should I add this to the code?
- `curve_scores()` in `evaluate.py`: per-curve WAPE and signed bias.
- `Flat` as a reference strategy.
- A headline table at the top of notebook 02 with WAPE vs flat for each test.

### Me (2026-12-06T07:14:50)

okay seems good approach. add the code. and update read me that this as main figure to check how much as far from actual data - so that our goal is "from baseline, make the figure smaller"

### Claude (2026-12-06T07:14:59)

I'll write the tests first: per-curve scores, the headline summary, and the `Flat` reference strategy.

### Claude (2026-12-06T07:15:20)

Red, as expected. Now the code:

### Claude (2026-12-06T07:15:38)

85 tests pass. Now the notebook: a main-figure section right after the fixtures are built.

### Claude (2026-12-06T07:16:19)

The section 3 header landed after its code cells. I'll move it above them.

### Claude (2026-12-06T07:16:29)

Now the README: the main figure and the goal.

### Claude (2026-12-06T07:16:43)

The README's strategy list should mention `Flat` too.

### Claude (2026-12-06T07:16:50)

The main figure is in the code, the notebook and the README. All 85 tests pass, and the notebook runs from start to finish. Nothing is committed yet.

**The code**
- `curve_scores()` in `src/ltv/evaluate.py` gives one row per predicted curve, with its WAPE and signed bias over the hidden horizons. A curve with any blank horizon gets no WAPE, so leaving hard horizons blank can't improve the score.
- `headline()` in the same file is the main figure: the median WAPE across curves for each test and strategy. It also shows how many curves were scored, the median bias, and the share of curves predicted too high.
- `Flat` (in `src/ltv/strategies/flat.py`) carries the last reliable value forward. It's the do-nothing bar that any strategy has to beat.
- Tests for both are in `tests/test_curve_scores.py` and `tests/test_flat.py`.

**Notebook 02** has a new section 2, "Main figure: median WAPE", with the headline table and the C results per segment. The detail sections are renumbered after it.

**README:** the "What better than baseline means" section is replaced by "Main figure: median WAPE". It defines the figure, states the goal as making Baseline's figure smaller, explains why the formula looks the way it does, and gives the starting numbers:

| Test | Curves | Baseline | Flat |
|---|---|---|---|
| A/B mask | 61 | **0.21** | 0.52 |
| C backtest | 16 | **1.04** | 0.63 |

So the target is to bring the C backtest figure below 1.04, and below Flat's 0.63, without pushing the A/B figure above 0.21. Differences under about 0.2 on the C side are noise, because it rests on only 16 overlapping curves.

Do you want me to commit this on `feat/explore-notebook`?

### Me (2026-12-06T07:19:12)

one thing to change - we are going to find best approach per segment - not using one unified strategy for all segment - so we need to change the framing.
the WAPE median between segments is just for reference.

we will look at segment by segment to find best strategy

### Claude (2026-12-06T07:19:21)

I'll make the per-segment median WAPE the main figure and keep the cross-segment median as a reference. First, which segments each test can actually score:

### Claude (2026-12-06T07:19:27)

Grove has no truth in either test. Cobalt's A/B evidence is a single short curve. Iris and juniper aren't C segments, so they're reference only. Now the code, tests first:

### Claude (2026-12-06T07:19:46)

Now notebook section 2: the per-segment table is the main view, with the pooled median below it as a reference.

### Claude (2026-12-06T07:20:11)

The tables match the reading. Now the README section:

### Claude (2026-12-06T07:20:31)

The main figure is now read one segment at a time, and the median over all segments is labelled as a reference only. All 86 tests pass, and the notebook runs from start to finish. Nothing is committed yet.

**Code (`src/ltv/evaluate.py`)**
- `by_segment(curves)` is the main figure: the median WAPE of each segment's curves, for each test and strategy.
- `overall(curves)` is the median over all segments. Its docstring says it's a reference only and no segment's strategy is chosen from it.
- `headline` is replaced by these two, and the tests are updated to match.

**Notebook 02, section 2** now opens with a per-segment table (one row per C segment), followed by the overall median as a reference. Below it is a reading of each segment:

| segment | C backtest: Baseline vs Flat | A/B mask: Baseline vs Flat | what the figure says |
|---|---|---|---|
| aurora | 0.44 vs **0.15** | **0.21** vs 0.54 | the two tests disagree |
| borealis | 3.92 vs 2.65 | **0.18** vs 0.55 | both strategies fail on C, where the curve falls below 0 |
| cobalt | 1.97 vs 1.50 | 0.06 vs 0.31 (1 curve) | like borealis on C; too little A/B evidence to judge |
| dune | 0.15 vs 0.14 | 0.46 vs **0.36** | Flat is as good on C and better on A/B |
| ember, harbor | no truth | **0.18** / **0.32** vs about 0.55–0.60 | Baseline does well on A/B, but gives no value on C |
| fjord | no truth | 0.41 vs 0.44 | about even |
| grove | no truth | no truth | nothing to choose a strategy from |

On the C side, differences under about 0.2 are noise, because each segment has only 4 overlapping curves.

**README:** the section is renamed "Main figure: median WAPE per segment".
- The goal is now, for each segment, to start from Baseline's figure and find a strategy that makes it smaller.
- A change helps a segment if it lowers that segment's figure on one test without raising it on the other.
- The A/B figure measures the method on that segment's mature curve shape, not on C's data.
- The segment assignment table now carries each segment's winning strategy and its figure.
- The table above is in the README as the starting point.

Do you want me to commit this on `feat/explore-notebook`?

### Me (2026-12-06T07:22:04)

explain what is the "curves" kind in no.2 section of the notebook

### Claude (2026-12-06T07:22:12)

"curves" isn't a kind of test. It's the **number of curves behind each median**, and I put it under a "kind" header by mistake.

**How it got there.** The main table's columns have two header rows, `kind` (the test) and `strategy`. The first four columns fit that: `(backtest, baseline)`, `(backtest, flat)`, `(ab_mask, baseline)`, `(ab_mask, flat)`. I then added two count columns, `("curves", "backtest")` and `("curves", "ab_mask")`. The table therefore shows "curves" in the `kind` row and the test name in the `strategy` row, which is misleading.

**What the counts mean.** For each segment, they're how many predicted curves the median WAPE is taken over:
- **C backtest:** 4 curves per segment, one for each shift k = 30, 60, 90 and 120 days. Ember, fjord, harbor and grove have none, because they never reach 500 FTDs.
- **A/B mask:** the number of (market, cutoff) combinations that could be built for that segment. Aurora has 10 (A and B, each cut at 5 points); cobalt has 1 (A only, cut at D30, with truth only at D40 to D60); grove has 0.

The counts show how much to trust each median: one built on 1 curve, like cobalt's A/B figure, means far less than one built on 10.

**Fix I'd suggest:** keep the count with each test, so every test has three columns (Baseline WAPE, Flat WAPE, curves). For example, `backtest: baseline | flat | n` and the same for `ab_mask`. Then nothing appears under the wrong header. Should I make that change?

### Me (2026-12-06T07:23:22)

then another question - what is the exact reason we have NaN value in the table in the notebook?

### Claude (2026-12-06T07:23:33)

Every NaN in that table means the same thing: **the segment has no curve at all for that test, because no truth exists for it.** None of them comes from a strategy abstaining. The pooled reference table shows `scored = curves` (61 of 61 on A/B, 16 of 16 on C), so every curve that exists was scored.

**C backtest is NaN for ember, fjord, grove and harbor.** A backtest truth cell needs today's matured-user count to be at least 500 (and below 500 before the shift). These four segments never reach 500 at any horizon (at most 393, 350, 70 and 19 users). So `backtest_fixture` creates no truth cell for them, `evaluate` produces no rows, and there's no curve. The final `reindex(C_SEGMENTS)` then adds their rows back as NaN.

**A/B mask is NaN for grove.** Grove has no curve in Market B. In Market A it's `observed` only through D120, always below 500 FTDs (113 at most), and blank after that. Truth needs a hidden `observed` point with at least 500 FTDs, so `ab_mask_fixture` raises `FixtureError` ("no truth") at every cutoff, and `ab_mask_fixtures` skips it.

**The count columns are NaN for the same reasons:** they count curves that don't exist. A count of 0 would be clearer than NaN there.

**A NaN that could appear later, but doesn't yet:** a curve that exists but gets no WAPE because the strategy left a hidden horizon blank, or because the truth sums to 0. That case shows up as `scored < curves`. It doesn't occur with Baseline or Flat today, but it will matter once a strategy starts abstaining.

When I restructure the columns as suggested, I can show the two cases differently: "no truth" where the test has nothing for that segment, and "abstained" where the strategy left a curve blank. Do you want that included?

### Me (2026-12-06T07:24:44)

so actually the reason is the existing data doesnt meet requirement "maturity"
right?

### Claude (2026-12-06T07:24:51)

Not quite. It's mostly **sample size, not maturity**. The brief treats them as two separate checks, and here the 500-FTD support threshold is the one that fails.

**C backtest:** these segments are too small in total, whatever their age.

| segment | users in C, all ages |
|---|---|
| ember | 393 |
| fjord | 361 |
| grove | 71 |
| harbor | 19 |

Even if every user were fully matured, no horizon could reach 500, so they can never produce backtest truth. Maturity would only explain it if a segment had more than 500 users that simply weren't old enough yet, and none of these does.

**A/B mask, grove:** mainly sample size too. A/grove is `observed` at no more than 113 FTDs, and Market B has no grove curve. It also has no values after D120. That part is a maturity limit, but the curve would still fail the 500 rule even where it has values.

So the NaNs say that the evidence is too thin to be trusted (under 500 FTDs), not that it is too young. Maturity is what makes the C backtest unable to reach long horizons for the large segments, such as aurora stopping at D180. That limit appears in which horizons get scored, not as NaNs in this table.

### Me (2026-12-06T07:25:39)

yeah what i meant by that is the FTD filtering. that is the only reason. right?

### Claude (2026-12-06T07:25:43)

Yes. Every NaN in that table comes from the 500-FTD filter on the truth (the `truth_min_ftd=500` setting in both fixture builders).

- **C backtest:** ember, fjord, grove and harbor never reach 500 matured users at any horizon, so they have no truth cells.
- **A/B mask, grove:** A/grove's observed points are at most 113 FTDs, so it has no truth. It also has no B curve and no values after D120, but the filter alone would already rule it out.

That filter belongs to the tests, not to the strategies, so the gap could be closed by lowering `truth_min_ftd` for these segments. The trade-off is that the truth itself becomes noisy: a 19-user mean for harbor would make a poor yardstick.

### Me (2026-12-06T07:26:56)

okay. i think its little embressing situation - seems like its also the data we need to utilize, but its too small to fit the strategy.

so maybe current direction is right - dont fit the model on the data.
does our doc (README or sth) explicitly mention that?

### Claude (2026-12-06T07:27:12)

Only partly. The docs record the **facts** but not the **principle**.

**What's written:**
- README, "Limitation": ember, fjord, grove and harbor never reach 500 FTDs in C, so the C backtest says nothing about them, and their recommendation rests on the A/B test and reference evidence.
- README, main-figure table: they have no C truth, and Baseline gives them no value on C.
- `docs/specs/baseline.md`, Decisions: Baseline abstains rather than publish a mean of 5 users (C/harbor), because that conflicts with the 500-FTD rule.

**What's missing:** a plain statement of the rule, such as: *"C data below 500 FTDs is never used as truth and never used to fit a curve shape. For those segments, the shape comes from evidence that meets the bar (A/B curves of the same segment), or the value is left blank with a reason."* The README also says "any support threshold belongs to the strategy". Read on its own, that sentence allows a strategy to fit on 393 users.

This situation isn't embarrassing. The brief expects it: it asks you to assess which horizons are "too immature or too sparse", to judge whether A/B curves can cover unsupported C horizons, and it explicitly allows "no value" with a reason. Four of eight segments being too thin is the main thing the analysis has to handle well.

One decision before I write the rule:

**Need your call:** can sub-500 C data still be used as a **level anchor**? For example, ember has about 390 users through D60. A strategy could take ember's A/B curve shape and scale it to C's observed early level, stating the count in its reason. The alternatives are to use the A/B curve unscaled, or to leave the value blank.
- **Option 1, strict:** don't use sub-500 C data at all. The rule is simple, but C's own level is ignored, and the brief notes that C differs from A/B.
- **Option 2, anchor only:** never fit a shape on it, but allow a level scale, with its count and uncertainty stated. This uses more of C, but the anchor can't be checked by the C backtest, which has no truth for these segments.

I'd lean towards option 2, with the anchor's effect reported next to the unscaled version. Which do you want before I add the rule to the README?

### Me (2026-12-06T07:27:33)

report again - what change would you make /brief-report

### Claude (2026-12-06T07:27:38)

- **Issue:** The README states that ember, fjord, grove and harbor have no C truth, but it never says how C data below 500 FTDs may be used, and its line "any support threshold belongs to the strategy" would even allow fitting a curve on 393 users.
- **Solution:** Add one rule to the README and to `docs/specs/two_tests.md`: C data below 500 FTDs is never truth and never fitted for curve shape, so these segments get their shape from the same segment's A/B curve or get no value with a reason; the only open point is whether their sub-500 early level may still scale that A/B shape.
- **Next step:** Need your call: should sub-500 C data be allowed as a level anchor (option 2, which I recommend, reported next to the unscaled version) or not used at all (option 1); I'll write the rule once you choose.

### Me (2026-12-06T07:29:05)

i dont get "anchor only" meaning exactly. explain again

### Claude (2026-12-06T07:29:07)

A concrete example will make this clearer, so I'll pull ember's real numbers.

### Claude (2026-12-06T07:29:23)

The difference is between a curve's **shape** and its **level**, so I'll use ember as the example.

**Two things a curve has**
- **Shape:** how much it grows from one horizon to a later one. A/ember grows from 7.64 at D60 to 23.15 at D360, a factor of about 3.0. B/ember grows from 6.06 to 31.38, a factor of about 5.2.
- **Level:** how high the curve sits for this market's own users. C/ember's mean at D60 is 5.41, over 380 users. That's lower than A's 7.64 and close to B's 6.06.

**C/ember's own data**

| horizon | D7 | D30 | D50 | D60 | D90 | D120 | D150 |
|---|---|---|---|---|---|---|---|
| users | 393 | 389 | 385 | 380 | 291 | 190 | 48 |
| mean VTD | 3.43 | 0.52 | 4.34 | 5.41 | −1.94 | −1.00 | 18.61 |

The points jump around. A shape fitted through them would be meaningless: a line through 0.52, then −1.94, then 18.61 on 48 users.

**Three ways to produce C/ember at D360**

| Approach | What it uses from C | D360 (with A's shape) |
|---|---|---|
| **Fit on C** (ruled out) | C's points, for both shape and level | noise |
| **Option 1, strict** | nothing: take A's value as it is | 23.15 |
| **Option 2, anchor only** | one number, C's D60 level; the shape still comes from A | 5.41 × 3.0 ≈ **16.4** |

So "anchor only" means C's thin data is used **only to set the starting height**, never to decide how the curve grows. The growth always comes from a curve that met the 500 bar.

**Why it might be worth it:** if C users are less valuable than A users from the start, option 1 overstates every value, and the anchor corrects that using C's own users.

**Why it's risky:**
- The anchor carries C's noise. Anchoring at D50 (4.34) instead of D60 (5.41) moves D360 by about 20%. Averaging several early points would reduce that.
- It can't be checked on C, because these segments have no C truth, so it rests on judgment.
- A and B disagree on shape for ember (a factor of 3.0 vs 5.2), and that spread is probably the larger uncertainty anyway.

If you choose option 2, I'd report it as "anchored, with an unscaled version alongside", so the effect of the anchor is visible in each segment's result.

### Me (2026-12-06T07:34:36)

i think its bit complex.
If i just choose, I will just do like (after reading the situation i changed my mind)
- use strict FTD filtering on market A and B - since that is already built on it
- dont use FTD filtering on the market C - since that is initial market, and just using all the C data could fill the part what FTD filttered A/B data misses - and also because they are only actors on the market now we are going to predict

### Claude (2026-12-06T07:34:57)

Your first point holds: A/B were built with the 500 rule, so keep it there. The reason behind your second point is right too: C's users are the market we're predicting, so C's own data should count. But "no filter on C at all" goes too far in three places.

**1. The maturity mask must stay.** `days_observed >= n` isn't a judgement call. Without it, immature cells carry fake values (96% of them simply repeat the last observed value). I assume you mean only the 500-FTD filter, but it's worth saying outright.

**2. Small C means are noisy, and one whale can move them.**

| cell | users | mean VTD |
|---|---|---|
| ember D150 | 48 | 18.61, while D120 (190 users) is −1.00 |
| harbor D360 | 5 | one user moves it by 20% of the total |

The brief explicitly grades "correct treatment of … sample size" and asks which C observations are "too sparse". Dropping the filter is allowed, but it has to be argued and its effect measured, not assumed.

**3. The tests still need a filter on the truth.** If C's backtest truth is unfiltered too, harbor's "truth" is a 5-user mean, and a WAPE measured against it means nothing. Strategy *inputs* and test *truth* are two separate decisions.

**What I'd do: a version of your idea that stays defensible**
- **A/B:** strict 500, as you say.
- **C as strategy input:** no fixed 500 gate. The code already allows this: every point carries its `ftd_count`, and `min_ftd` belongs to each strategy. A strategy may use thin C data, but its reason has to state the count.
- **C as test truth:** keep a minimum. 500 is the rule now. A lower bar such as 100 would give ember and fjord a backtest, at the cost of noisier truth.
- **Then measure it:** compare Baseline at `min_ftd=500` with lower values on the backtest. The test then decides whether unfiltered C helps, rather than us asserting it.

**Need your call:** should the C backtest truth stay at 500 FTDs, or drop to something like 100 so that ember and fjord can be tested? Grove and harbor stay untestable either way, with 71 and 19 users in total.

### Me (2026-12-06T07:38:18)

aahaa yeah i have refined approach
no.1 stays - about the A/B
but for C, there are two parts
- for testing (the backtest), we can use all the data wihtout filtering - since the users are fixed
- for predicting (when we make final result), apply the filtering as we do on A/B market

how about this

### Claude (2026-12-06T07:38:39)

Yes, I think this works, and it's cleaner than what I proposed. It also has one real strength: **the test now scores exactly what the final prediction will do.** The strategy filters at 500 as it will in production, and the truth is whatever C's users really did.

**Why it's sound**
- Strategy input is filtered at 500 in both the backtest and the final prediction, so the thing tested is the thing delivered.
- The truth isn't an estimate of anything; it's what these users actually did. Leaving out real data from the yardstick only costs coverage.
- Ember and fjord get a C check, which they can't have now. For those segments it is the only way to see whether A/B-based curves fit C's real users.

**Two things to keep visible (not to filter)**
1. **Small-n truth is mostly noise.** Harbor's D360 truth would be 5 users, and ember's D150 is 48 users at 18.61 while its D120 is −1.00. A WAPE against such a truth measures a few individuals as much as the strategy. So `truth_n` should sit next to every per-segment figure, and a figure resting on tens of users should be read as weak evidence, not as a verdict.
2. **"The users are fixed" only holds partly.** The truth at D150 comes only from users old enough to have reached D150 (48 for ember), while the input at D60 covered 380 users. So the truth describes the oldest users, not the whole segment. That's acceptable, but worth stating.

**Code change**

`backtest_fixture` currently uses one threshold for two different jobs. I'd split it into two settings:

| setting | what it decides | value |
|---|---|---|
| `hidden_below` | which horizons count as hidden, i.e. below the strategy's filter before the shift | 500 |
| `truth_min_ftd` | how many users a truth cell needs today | 1, meaning no filter |

The per-segment table would also show the truth user count. The C backtest would then cover ember and fjord too. Grove and harbor would get a few cells, built on very few users.

Should I implement it, and update the README and spec with this rule: A/B strict, C filtered for prediction, and C unfiltered as test truth?

### Me (2026-12-06T07:40:29)

explain your final suggestion in simple way again

### Claude (2026-12-06T07:40:33)

**The rule, in three lines**
1. **A/B:** use only points with at least 500 FTDs, as before.
2. **C, when predicting:** a strategy also uses only C points with at least 500 FTDs, in the backtest and in the final result alike.
3. **C, when testing:** the truth is whatever C's users really did, with no 500 filter.

**Why:** the test now checks exactly what the final prediction does, against all of C's real data.

**What changes in the code:** the backtest currently uses one number (500) for two jobs. I'd split it in two:
- **Which horizons are hidden:** those below 500 FTDs before the shift. This stays at 500.
- **Which horizons have a truth:** any horizon with at least one user today. This becomes 1, meaning no filter.

**What we get:** ember and fjord can now be tested on C. Grove and harbor get a few cells too.

**One thing to watch:** some truths will rest on very few users (harbor's D360 is 5 people), so the table shows the user count next to every figure, and a figure built on few users counts as weak evidence.

### Me (2026-12-06T07:41:26)

go ahead, implement it and update the README

### Claude (2026-12-06T07:41:45)

Tests first. The backtest gets its two separate settings, and curve scores record how many users stand behind the thinnest truth cell.

### Claude (2026-12-06T07:42:06)

Red, as expected. Now the code:

### Claude (2026-12-06T07:42:20)

Green. Now let me see what the new backtest gives on real data before rewriting the notebook and README.

### Claude (2026-12-06T07:42:53)

Now section 3's table and chart. The chart has to cope with segments where Baseline gives no value, and it marks truth below 500 users as hollow points.

### Claude (2026-12-06T07:43:56)

The legend is complete. Now the README and the spec.

### Claude (2026-12-06T07:44:26)

The new rule is in the code, the notebook, the README and the spec. All 87 tests pass, and the notebook runs from start to finish. Nothing is committed yet; that includes the earlier WAPE, per-segment and `Flat` changes.

**The rule (README, new section "Support rule: 500 FTDs")**
- A/B: only points with at least 500 FTDs count.
- C, when a strategy predicts: only points with at least 500 FTDs, in the backtest and in the final result alike.
- C, as test truth: no filter. Every horizon with at least one matured user counts.
- The maturity rule (`days_observed >= n`) stays separate and always applies.

**Code**
- `backtest_fixture` now has two settings. `hidden_below=500` decides which horizons are hidden, and `truth_min_ftd=1` decides which have a truth.
- Each curve's score now records `min_truth_n`, the user count behind its thinnest truth cell, so a weak yardstick is visible.

**What changed in the results (C backtest, Baseline vs Flat)**

| segment | C backtest | fewest truth users |
|---|---|---|
| aurora | 0.44 vs 0.15 | 615 |
| borealis | 1.14 vs 1.07 | 69 |
| cobalt | 2.86 vs 1.58 | 58 |
| dune | 0.33 vs 0.21 | 116 |
| ember, fjord, grove, harbor | no value | 48, 33, 6, 5 |

- **All eight segments now have C truth.** For ember, fjord, grove and harbor, Baseline and Flat give no value, so those 16 curves are counted but not scored. They are open for the next strategy, for example one that uses the segment's A/B shape.
- **Borealis, cobalt and dune now reach longer horizons**, but on thinner truth. On C, Baseline is worse than Flat in all four of these segments.
- **The thin-truth risk is real.** Borealis's D240 truth is +210 on 69 users, right after −33 at D210. That one cell pushes borealis's figure from 3.92 to 1.14, so for borealis the figure measures a few users more than it measures the strategy. The notebook and README now say so.

**Decision for later:** should a curve's figure be guarded against a single thin truth cell, for example by weighting cells by their user count? I left the rule as you set it and only made the risk visible.

Do you want me to commit all of this on `feat/explore-notebook`?

### Me (2026-12-06T08:01:30)

commit in this branch

### Claude (2026-12-06T08:01:37)

I committed everything on `feat/explore-notebook` as `2a4a5f3`, and the working tree is clean. The commit includes:

- the per-segment median WAPE as the main figure, with the pooled median kept as a reference only
- the `Flat` strategy as the do-nothing bar
- the support rule, with the backtest's two settings now separate
- the matching README, spec and notebook 02 updates

I haven't pushed it.
