---
id: two_tests
status: ready
owner: Wonbin Kim
---

# Two tests: C backtest and A/B mask

## Intent
Scenario fixtures filled C's unknown cells with an invented future, so a good score on them only showed that a strategy agrees with that invention. This spec drops them and judges strategies on two tests where the truth is real data:

- **C backtest**: move C's snapshot back k days and predict what C's users really did at the horizons that were below 500 FTDs then.
- **A/B mask**: keep the first part of a mature A/B curve and predict its hidden observed points.

The C backtest covers short to mid horizons on C's own users. The A/B mask test is the only one that reaches D240 to D360, under the assumption that C's curves continue the way A/B's did.

## Shape

Both tests must feed the same strategy, but C is user-level and A/B is aggregated. A strategy therefore sees one segment's **points**: matured-user count and mean VTD at each horizon. That is all Baseline uses.

```mermaid
flowchart LR
  C["C cohort (masked)"] -->|"shift days_observed by k"| CP["cohort_points"]
  AB["A/B curve"] -->|"keep D7..last_known"| AP["ab points"]
  CP --> E["Evidence(segment, target points, reference)"]
  AP --> E
  E --> S["Strategy.estimate(evidence)"]
  S --> CU["Curve"]
  CU --> EV["evaluate: score hidden horizons only"]
```

```diff
  src/ltv/
    evidence.py     Points, Evidence(segment, target, reference), cohort_points, c_evidence
    strategy.py     Strategy.estimate(evidence) -> Curve   (segment now lives in Evidence)
    strategies/baseline.py   reads evidence.target only
    fixtures.py     Fixture(known: segment -> Evidence), backtest_fixture, ab_mask_fixture, ab_mask_fixtures
    evaluate.py     known_ftd_count from the fixture's own points
-   scenario/       (removed)
- docs/specs/scenario_futures.md
- notebooks/02_baseline_on_scenarios.ipynb
+ notebooks/02_baseline_on_two_tests.ipynb
```

Behaviors:

- **B-1** `Points` holds `ftd_count` and `mean` for the 17 horizons. A count is an int >= 0. `mean` is None exactly when the count is 0, and is finite otherwise. Anything else raises `PointsError`.
- **B-2** `cohort_points(cohort, segment)` counts the segment's non-NA `vtd_dN` cells and takes their mean, per horizon. A segment with no users gives all counts 0.
- **B-3** `backtest_fixture(cohort, reference, k, hidden_below=500, truth_min_ftd=1)` shifts every user's `days_observed` back by k, drops users who fall below 0, and masks cells that become immature. The strategy sees the shifted points of each segment and the whole reference. Truth is today's mean and count at every horizon where the shifted count is below `hidden_below` and today's count is at least `truth_min_ftd`.
- **B-4** `ab_mask_fixture(reference, market, segment, last_known)` keeps the curve's points through `last_known` (each must be `observed` with a value) and sets every later horizon to count 0. The strategy's reference has every row of that (market, segment) removed. Truth is every hidden horizon that is `observed` with `ftd_count >= truth_min_ftd`. `extrapolated` rows are never truth, because Baseline produced them. A fixture with no truth raises `FixtureError`.
- **B-5** `ab_mask_fixtures(reference, last_known_options)` builds every (market, segment, last_known) that B-4 accepts.
- **B-8** `curve_scores` gives one row per curve with its WAPE, signed bias and `min_truth_n` (the user count of its thinnest truth cell). A curve with any abstained horizon gets no WAPE. `by_segment` is the main figure (median WAPE per segment, test and strategy); `overall` pools segments and is a reference only.
- **B-6** `evaluate` scores only the truth cells, so a backtest never scores horizons that were already reliable before the shift, and an A/B fixture never scores the points it was given. `known_ftd_count` is the count in the strategy's own points.
- **B-7** Baseline's output on C is unchanged by the refactor (its existing tests, including the real-data D360 pins, pass).

## Decisions
- Scenario fixtures are removed, because a truth made from an assumed future cannot show that a strategy predicts well (owner decision).
- Count and mean per horizon are now computed outside strategies (`cohort_points`), reversing core_contract's "no derived view in Evidence". Aggregation has one correct answer, like the maturity mask, and it is the only form in which C and A/B can reach the same strategy. The support threshold stays inside each strategy.
- A strategy sees one segment's points, not the user-level cohort. A strategy that needs user-level data (for example, trimming extreme users) can then only be tested on the C backtest, and would need its own input. That is deferred until such a strategy exists. The extreme-value analysis is done in the notebook.
- In an A/B mask fixture the strategy's reference excludes the whole target curve, so a reference-borrowing strategy cannot read the hidden part. It still sees the same segment in the other market, which is how the test can later judge borrowing from A/B.
- The backtest's two thresholds are separate (owner decision). `hidden_below=500` matches the rule strategies apply to C when predicting, so a horizon that was already usable before the shift is never scored. `truth_min_ftd=1` keeps every real outcome in the truth, because the truth is what the users did, not an estimate; thin truth is shown through `min_truth_n` rather than filtered out.
- Support rule (owner decision): A/B values count only with ≥ 500 FTDs; strategies use C points only with ≥ 500 FTDs, in the backtest and the final prediction alike; C test truth is not filtered.
- Baseline no longer has a "segment has no users" case. Such a segment has all counts 0 and abstains through the normal fewer-than-min_points rule, with the counts in the reason.
