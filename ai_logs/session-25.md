## Session 25: 2026-12-05T19:48 UTC (d2c86c2b)

### Me (2026-12-05T19:48:37)

lets make a notebook under @notebooks/ to visualize how baseline logic @src/ltv/strategies/baseline.py works on the scenarios @src/ltv/scenario/ ( market C pase, A, B)

read @README.md and codes to understand first, and show me your plan for the notebook content

### Claude (2026-12-05T19:48:38)

I'll read the scenario code, spec, and supporting modules first.

### Claude (2026-12-05T19:49:11)

I've read the README, the specs, the scenario, fixture, evaluator and strategy code, and the existing notebook. I also ran Baseline on today's Market C to see what it gives. Here is my plan for the notebook.

## What I found that shapes the plan

1. **Baseline's estimate is identical in all three scenarios.** A scenario fixture's known part is real C exactly as it is today, so Baseline sees the same input every time. Only the truth changes from scenario to scenario, so each plot should be "one Baseline line against three truth lines".
2. **Baseline only has something to say for 4 of the 8 segments.** It extrapolates aurora (D360 = 74.4), borealis (7.1), cobalt (26.4) and dune (58.1). For ember, fjord, grove and harbor every horizon is `unavailable`, because each has fewer than 4 points with 500 or more FTDs. For those segments the notebook shows the abstention and the futures it declined to guess.
3. **"Observed" cells still have errors.** Baseline's observed points are means over matured users only. Scenario truth is the mean over all users, with the immature ones filled in. So there is some error even before D180, and it's worth showing.
4. **Not every future can be built for every segment.** Some (segment, future) pairs raise `ScenarioNotApplicable`, for example borealis/follow_B has `no_reference` and harbor has `no_frontier`. The notebook records the reason instead of skipping them silently.

## Proposed notebook: `notebooks/02_baseline_on_scenarios.ipynb`

The notebook stays thin like 01: it imports from `src/`, adds no new logic, and reuses 01's colour and panel style (C blue, A orange, B aqua).

**0. Setup**
- Load the cohort and reference, set up `Evidence`, and define the segment list and colours.

**1. The scenario configuration (one table)**
- For each segment: `min_users`, `scale`, which of the three futures can be built, and the `Reason` for any that can't.
- Built with a small `try_fill` helper that catches `ScenarioNotApplicable`, so the "not built, reason recorded" rule is visible.

**2. How Baseline builds its curve (no scenarios yet)**
- For each segment, one panel walking through Baseline's steps:
  - raw means per horizon, solid where there are 500 or more FTDs and hollow below that
  - the running max over the reliable points
  - the OLS line, floored at 0
  - the final running max (the output curve)
- Each point is coloured by `source` (observed, c_extrapolated or unavailable). The `reason` strings are shown in a table for D90, D180 and D360.
- This section shows the mechanism on its own, before any truth comes in.

**3. The three futures**
- For each segment, one panel with:
  - the scenario truth curves for c_pace, follow_A and follow_B
  - a vertical line at the frontier F
  - the observed C means up to F
- This shows how much the futures disagree past F before any strategy is involved.

**4. Baseline against the futures (the main plot)**
- For each segment: Baseline's curve plus the three truth curves, with the band between the highest and lowest future shaded as the "shape uncertainty".
- Below each panel, a small error strip showing the estimate minus the truth for each future, by horizon.

**5. Scores from `evaluate`**
- `evaluate(Baseline(), fixtures)` over all scenario fixtures.
- A pivot table of `abs_err` and `pct_err` by segment and future, at D90, D180, D270 and D360, plus a share-abstained column.
- A heatmap of signed error (estimate minus truth) by segment × horizon, one per future.

**6. Observations (markdown)**
- Written after running, from the numbers alone:
  - where Baseline's straight line matches c_pace and misses follow_A and follow_B
  - cobalt's negative c_pace, which Baseline floors at 0 and lifts with its running max
  - the segments where Baseline abstains, and whether abstaining was the right call given how far apart the futures are

## Questions before I build it

1. **Scenario configuration per segment.** I'd follow the spec's Shape table:
   - `min_users=500` for aurora, borealis, cobalt and dune, and `30` for ember, fjord and grove
   - `relative` scaling by default, and `absolute` for borealis and cobalt, whose D150 means are negative so relative scaling can't be built for them

   Do you want that, or both scales shown as extra futures?
2. **Building fixtures.** One fixture per future, built with `per_segment` across all segments, can't work: a single unbuildable segment makes the whole `Scenario` raise. So I'd build one fixture per (segment, future), each using a `per_segment` over just that segment's users. Is that acceptable, or would you prefer a helper in `src/`? (It would be out of the scenario spec's scope.)
3. **Commit.** I'd commit the notebook with its outputs run, matching 01. Is that okay?

### Me (2026-12-05T19:50:02)

go with spec defaults, per-segment fixtures, commit with outputs

### Claude (2026-12-05T19:50:12)

I'll draft the notebook code as a script first, so I can check the numbers before writing up the observations.

### Claude (2026-12-05T19:50:22)

The numbers match the spec's Shape table. Next I'll write the notebook builder.

### Claude (2026-12-05T19:51:31)

It ran without errors. Next I'll look at the plots and tables.

### Claude (2026-12-05T19:52:13)

Before writing the observations, I'll check the cohort-drift explanation for the errors at "observed" horizons.

### Claude (2026-12-05T19:52:44)

Two small fixes: the grove and harbor titles overlap, and the heatmap draws boxes on rows that have no data. I'll also note in point 2 why borealis shows +343%.

### Claude (2026-12-05T19:52:59)

The plots look right. Committing the notebook:

### Claude (2026-12-05T19:53:11)

I've added `notebooks/02_baseline_on_scenarios.ipynb` and committed it with its outputs on `feat/explore-notebook` (commit 2ba51e3). It runs top to bottom without errors.

**Notebook sections**
1. **Configuration table.** Each segment's `min_users`, `scale` and frontier F, and whether each of its three futures was built. 16 of the 24 (segment, future) pairs were built. The other 8 show their `ScenarioNotApplicable` reason (for example, harbor has `no_frontier`).
2. **How Baseline builds its curve.** For each segment: raw means, then the running max, then the OLS line floored at 0, then the final running max. The redrawn curve is asserted equal to `Baseline.estimate` at every horizon, so the illustration can't drift from the code. A table shows the `reason` strings at D90, D180 and D360.
3. **The three futures.** Truth curves for each segment, with F marked. The futures that couldn't be built are named in the panel titles.
4. **Baseline against the futures.** Baseline's curve, shaded between the lowest and highest future, with an error strip underneath. Only the 4 segments where Baseline gives values are drawn; the other 4 abstain at every horizon.
5. **`evaluate` scores.** A summary of valued and abstained counts and mean absolute error, a table of signed and percentage errors at D30, D90, D180, D270 and D360, and a heatmap of relative error for each future.
6. **Observations.**

**What the observations say**
- **Errors appear even at observed horizons.** Users old enough to reach D90 are worth much more than younger ones: aurora's D30 mean is 11.74 against 1.30. Baseline only averages the older users, so it overstates D90 by 35% for aurora and 41% for cobalt.
- **Baseline overshoots aurora and dune at D360.** aurora: 74.4 against futures of 40–69. dune: 58.1 against 39–50. c_pace, the future closest to Baseline's straight line, gives Baseline its *largest* aurora error, not its smallest.
- **Baseline can't follow a decline, and that's the biggest failure.** cobalt's futures go negative because of whale users, but the running max and zero floor keep Baseline at +26. The D360 error is +42 to +187.
- **borealis goes the other way:** Baseline is flat at 7.1 while both futures reach about 40 (−82%).
- **Baseline abstains on half the segments.** ember, fjord, grove and harbor get no values at all. Where futures exist for them they are still far apart (ember D360 ranges from 17 to 33).

Two choices I made myself:
- Futures take their market's colour (c_pace blue, follow_A orange, follow_B aqua), matching notebook 01.
- The builder script isn't in the repo; the notebook itself is what's committed.
