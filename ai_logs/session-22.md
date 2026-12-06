## Session 22: 2026-12-05T17:23 UTC (3a39c321)

### Me (2026-12-05T17:23:23)

In this session we will make one notebook that @README.md says.
the scope of analysis for this session will be data about market a,b,c @data/ 

what im thinking about:
- data feature and maturity of market C - such as num of users per segment, days observed, etc
- VTD curve per segment in the market C
- some extreme values in the C
- VTD curve in the market A/B per segment
- comparison between C and A/B - about the curve

i wanna see graph for the curve
suggest the content of the notebook based on this

### Claude (2026-12-05T17:23:58)

Here's a proposed outline. I based it on a quick profile of the data, and a few things I found there are worth putting in the notebook.

## What the data already shows

- **Market C maturity is very uneven.** 15,338 users in total.
  - Only **aurora** and **borealis** have at least 500 FTDs past D30.
  - **cobalt** stays above 500 up to D90, and **dune** stays above 500 up to D180.
  - No segment has 500 FTDs at D360. The largest count there is dune with 116.
  - **grove** (71 users) and **harbor** (19 users) never get near 500.
- **Extreme values are large.** At D30 the median user VTD is about 4.5, but values run from **−4,090 to +6,626**. Dune's D30 mean is 21 against a median of 4.6, so a few users are moving the curve.
- **A/B coverage differs by segment:**
  - **fjord** has no Market A curve. **cobalt** and **grove** have no Market B curve.
  - **B/borealis** is NA beyond 5 horizons. **A/grove** is NA at 8 horizons.
  - Several reference curves are partly extrapolated: A/cobalt has 10 of 17 points extrapolated.
  - iris and juniper appear in A/B but not in C. They are context only.

## Proposed notebook: `notebooks/01_explore_markets.ipynb`

**0. Setup.** Import `load_cohort` and `load_reference` from `src/ltv`. Load everything through them so the maturity mask is always applied.

**1. Market C: data and maturity**
- 1.1 Users per segment, plus a histogram of `days_observed` per segment. This shows how old each cohort is.
- 1.2 Table of eligible FTDs (`days_observed >= n`) by segment × horizon (8 × 17), with cells at 500 or more highlighted. This answers part 1 of the brief.
- 1.3 Heatmap of the same table on a log colour scale, with the 500 line marked.
- 1.4 The trap: naive mean from the unmasked source vs the masked mean, for one or two segments. This shows why the mask matters.

**2. Market C: VTD curves by segment**
- 2.1 Table of observed mean VTD by segment × horizon.
- 2.2 Plot: one panel per segment, VTD against horizon. Points with 500 or more FTDs are solid; points below 500 are hollow or faded; immature horizons are left blank. A band of ±1.96·SE shows how noisy the sparse points are.
- 2.3 The median curve on the same panels, to show how far the mean is pulled by a few users.

**3. Market C: extreme values**
- 3.1 Distribution of user VTD at a few horizons (D30, D90, D180), on a symlog axis because values can be negative.
- 3.2 Concentration: the share of segment VTD that comes from the top 1% and top 10 users by absolute value.
- 3.3 Plot: the mean curve with all users, without the top N, and winsorised, per segment. This quantifies the effect the README asks for; nothing is removed.
- 3.4 The single biggest users per segment: their `days_observed`, and how their curve develops.

**4. Markets A/B: reference curves**
- 4.1 Coverage table of segment × market: observed, extrapolated or NA counts, and FTD at D7.
- 4.2 Plot: one panel per segment with A and B curves. Observed points use solid markers; extrapolated points use a dashed line or open markers.

**5. Comparing C with A/B**
- 5.1 Level: C observed points laid over the A/B curves on the same axes, per segment.
- 5.2 **Shape**, which matters most for unsupported horizons: each curve divided by its own value at an anchor horizon (for example D30), plotted for C, A and B together. If C's shape follows A or B where C is observed, that supports using A/B shape to fill C's later horizons.
- 5.3 Ratios C/A and C/B at each supported horizon. Is the ratio stable across horizons, or does it drift?
- 5.4 Summary table per segment: C support (last horizon with 500 or more FTDs), whether A/B exist and how much of them is observed, and whether the shapes agree. This feeds the segment assignment table later.

**6. Findings.** A few bullets per segment that point toward the strategies to build next.

## Decisions for you

1. **Plotting dependencies.** `matplotlib` and `jupyter` aren't in `pyproject.toml` yet. I'd add them as a `notebook` dependency group.
2. **Helpers.** The README says nothing should be shared except the Cohort. So I'd keep the cell counts, means and plot helpers inside the notebook rather than in `src/`. Agree?
3. **Shape anchor.** D30 keeps the most segments comparable. D60 is less noisy but drops ember, fjord and grove's support. My default is D30, with D60 as a check.
4. **Scope.** Should this notebook stay purely descriptive (EDA only), with strategies and evaluation going in a later notebook?

If this outline works, I'll build it.

### Me (2026-12-05T17:26:48)

agree with all. but
3. explain the topic again
4. purely descriptive - i will watch it first. we will still upgrade it in this session

### Claude (2026-12-05T17:27:50)

The shape-anchor explanation is coming with the result. Now I'm writing the notebook. I'll generate it from a script, run it, and check the plots.

### Claude (2026-12-05T17:30:00)

It runs end to end. Next I'm pulling out the plots and tables to check them.

### Claude (2026-12-05T17:31:36)

The notebook is ready at `notebooks/01_explore_markets.ipynb`. It is descriptive only, has run end to end with all outputs saved, and the 73 existing tests still pass.

## Point 3 again: the shape anchor

**The problem.** Market C can earn more or less per user than A or B. Plotting C's raw curve on top of A's mixes two questions: how high the curve is (level) and how it grows over time (shape). For C's unsupported horizons, shape is what matters. The question is whether C keeps growing after D90 the way A does.

**The method.** Divide each curve by its own value at one horizon, the anchor. Then every curve passes through 1.0 at the anchor, and what's left is growth relative to it. For example, "A at D180 = 3.2" means A's D180 is 3.2 × its D30. If C's indexed curve follows A's where C is observed, there's a reason to use A's later growth for C: estimate C's D360 as C's D30 × A's D360/D30.

**Why the anchor choice matters.** Every C point is divided by that one number, so any noise in the anchor goes into the whole indexed curve.
- **D30:** most users have reached it, but it's still noisy. Even for the large segments, the 95% interval is ±45–65% of the value. Ember's D30 mean is 0.52, so dividing by it makes the indexed curve swing wildly.
- **D60:** a single borealis user (−27,657) makes the mean negative, so the indexed curve can't be used at all.

Each panel title now shows "anchor ±X%", with a ⚠ when the interval is wider than the value itself. I added this because a fixed "near zero" threshold missed ember. Both D30 and D60 views are in the notebook.

## What the notebook shows

- **Maturity:** only aurora, borealis, cobalt and dune ever reach 500 FTDs, and none does past D210. I said D90 for cobalt last time; it's actually D150.
- **Extremes:** removing one user changes cobalt D150 from −37.9 to +7.3, and dune D360 from 71.9 to 11.6. Removing the top 1% of aurora users cuts its D180 from about 31 to about 12.
- **Dune** is the cleanest comparison: C sits between A and B, and the C/A ratio drifts slowly from 1.4 to 1.0.

Section 6 has a table per segment and three questions for the next step.

## Things to know

- **The raw file is read once on purpose.** Section 1.3 reads the parquet directly to show the naive vs masked comparison. This breaks the rule in `data.py` that it is the only reader. If you want, I can add a function to `ltv.data` that returns the unmasked frame instead.
- **New dependencies.** I added `matplotlib` and `jupyter` as a `notebook` group, so `pyproject.toml` and `uv.lock` changed.
- **How the notebook is made.** It is generated by `/private/tmp/claude-501/s/994078090874/scratchpad/build_nb.py`, with the findings text in `/private/tmp/claude-501/s/994078090874/scratchpad/findings.md`. I'll use those when we change it later this session.
- **Not committed yet.**

### Me (2026-12-05T17:44:28)

branch off and commit

### Claude (2026-12-05T17:44:34)

I created the branch `feat/explore-notebook` and committed to it as `b30ca96`. The commit has the notebook (with outputs saved) and the new `notebook` dependency group in `pyproject.toml` and `uv.lock`.

Nothing is pushed yet. The script that generates the notebook is still only in the scratchpad, not in the repo.
