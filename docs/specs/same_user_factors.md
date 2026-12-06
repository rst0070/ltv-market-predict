---
id: same_user_factors
status: draft
owner: Wonbin Kim
decision: D6 (docs/decisions.md)
---

# Same-user growth in `Points`

## Intent

Owner decision D6 opens strategy input to same-user growth. In C, the open mean at each horizon is taken over a different set of users. Its steps therefore mix real growth with users entering and leaving: aurora's D150 dip is one user leaving, and borealis's anchor is one user. Growth on one fixed set of users removes that effect.

This spec adds that growth to `Points` as one aligned field. Strategies still see no user rows, so whales stay invisible and D5 is unaffected.

## Shape

```mermaid
flowchart LR
  CO["Cohort (C, users)"] --> CP["cohort_points"]
  CP --> P["Points: ftd_count, mean, prior_mean (new)"]
  RF["A/B curves (aggregated)"] --> AB["ab_mask_fixture"]
  AB --> P2["Points: prior_mean all None"]
  P --> S["Strategy"]
  P2 --> S
```

```diff
  src/ltv/evidence.py   Points gains prior_mean; cohort_points fills it
  src/ltv/fixtures.py   backtest: from the shifted cohort (no change needed); ab_mask: prior_mean all None
  tests/                test_evidence, test_fixtures
```

## Contract

`Points.prior_mean: tuple[float | None, ...]`, aligned with `HORIZONS`. It defaults to all `None`, so existing callers keep working.

- At horizon `b`, with `a` the horizon before it, `prior_mean[b]` is the mean of `vtd_a` over **the users matured to `b`**. These are the same users, and the same count `ftd_count[b]`, as `mean[b]`.
- Same-user growth from `a` to `b` is then `mean[b] / prior_mean[b]`, or `mean[b] − prior_mean[b]` as a difference. Which one to use is the strategy's choice. The difference stays defined when values are near or below 0, as in borealis and cobalt.
- `prior_mean[b]` is `None` at D7, `None` when `ftd_count[b] == 0`, and `None` when the source cannot provide it (A/B curves).
- The support rule is the strategy's own, as before. The production rule reads `prior_mean[b]` as supported when `ftd_count[b] >= 500`.

## Behaviors

- **S-1** `cohort_points` sets `prior_mean[b]` to the mean of `vtd_a` over users whose `vtd_b` is not NA. Every such user also has `vtd_a`, because maturity is monotone.
- **S-2** `Points` validation requires `prior_mean` to be `None` exactly where it must be (D7, and wherever the count is 0). Where `ftd_count[b] > 0` it may be a finite real number or `None`; otherwise it raises `PointsError`.
- **S-3** A backtest fixture computes `prior_mean` from the shifted cohort only. Truth is unchanged, so nothing from after the snapshot leaks in.
- **S-4** An A/B mask fixture sets `prior_mean` to all `None`. The aggregated curves do not say whether consecutive points come from the same users, because their `ftd_count` differs.
- **S-5** `Baseline` and `Flat` ignore `prior_mean`, so their scores are unchanged. Every existing test passes unchanged.

## What it means for evaluation

- **Only the C backtest can judge a same-user rule.** On the A/B mask, `prior_mean` is absent, so a strategy must fall back to its present behaviour there. Its A/B mask figure then shows the fallback, not the new rule. Each segment's 3.0 says so.
- **Re-scoring:** after this lands, each segment's section 2 says whether same-user growth changes its decision model. A segment that changes gets a new candidate, judged by D7.

## Out of scope

- User ids, user rows, and anything per user (D5: whales stay in and invisible).
- A closed-cohort anchor: a level on the users matured to the last horizon. A strategy can chain `mean[b] / prior_mean[b]`, but deciding to anchor that way belongs to each segment.
- Same-user data for A/B. It does not exist in the supplied files.

## PR plan

1. **`Points.prior_mean`:** add the field, fill it in `cohort_points`, set it to all `None` in `ab_mask_fixture`, and add tests S-1 to S-5. No strategy changes.
2. **Re-score by segment:** update the notebook's `step_factors` helper to read `prior_mean`, then revisit aurora and borealis first, where same-user growth was the named missing signal. One commit per segment, as before.
