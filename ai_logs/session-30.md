## Session 30: 2026-12-06T15:11 UTC (b5a349fc)

### Me (2026-12-06T15:11:26)

check @docs/specs/same_user_factors.md 
get ready for the change on this repo.

and show me the plan.
we will just add commits on this branch

### Claude (2026-12-06T15:12:01)

The spec checks out against the code, and the change is small. I haven't changed anything yet.

**Current state**
- Branch `feat/explore-notebook` has no uncommitted changes, and all 182 existing tests pass.
- `Points` lives in `src/ltv/evidence.py:21`. Besides `cohort_points` and `ab_mask_fixture`, only test helpers construct it, and they pass `ftd_count` and `mean` by position. Adding a field with a default won't break them (S-5).
- S-1's claim that "maturity is monotone" holds. `check_cohort` requires `vtd_dN` to be missing exactly when `days_observed < N`. So any user who has `vtd_b` also has `vtd_a`.
- S-3 and S-4 need no code changes. The backtest already calls `cohort_points(shifted, …)`, and `ab_mask_fixture` builds `Points` without `prior_mean`, so it gets the all-`None` default. Both behaviours just need tests to lock them in.

## Plan: 3 commits, test-first

**1. `feat(evidence): Points.prior_mean with validation` (S-2)**
- Add `prior_mean: tuple[float | None, ...] = (None,) * len(HORIZONS)` to `Points`.
- `__post_init__` checks that the tuple has the right length. It must be `None` at D7 and wherever `ftd_count == 0`. Elsewhere it may be `None` or a finite real number; bools, NaN, inf and strings are rejected. Values are stored as `float`.
- Tests in `test_evidence.py`:
  - it accepts the default, all `None` and a mix;
  - it rejects a value at D7, a value where the count is 0, NaN, inf, a bool and the wrong length.

**2. `feat(evidence): cohort_points fills prior_mean` (S-1)**
- In the horizon loop, `prior_mean[b]` is the mean of `vtd_a` over users whose `vtd_b` is present (`users.loc[matured.index, vtd_col(a)]`).
- Tests:
  - On the existing `_cohort` helper data, where `vtd = base + n`, the same-user difference `mean[b] − prior_mean[b]` is exactly `b − a`. That makes a clean check.
  - One user leaving changes `mean` but not the growth on the users who stay.
  - An empty segment gives all `None`.

**3. `test(fixtures): prior_mean in backtest and A/B mask` + docs (S-3, S-4)**
- Backtest test: `known[seg].target.prior_mean` matches the shifted cohort, and the truth is unchanged.
- A/B mask test: `prior_mean` is all `None`.
- Docs: set the spec's `status` to implemented and D6's status in `docs/decisions.md` to "implemented (prior_mean on Points)".

I'll run the full suite after each commit. S-5 means every existing test should still pass unchanged.

## Not in this plan
- **Notebook re-scoring.** Under "What it means for evaluation", each segment's section 2 in `03_segment_by_segment.ipynb` says whether same-user growth changes its decision model. That's analysis per segment, separate from this contract change, so I'd do it next as its own commits.
- **Spec status.** The spec is still marked `draft`. Should I set it to `ready` before starting, or go straight to implemented in commit 3?

Should I go ahead with commits 1–3?

### Me (2026-12-06T15:12:09)

go ahead

### Claude (2026-12-06T15:12:16)

Red as expected. Now the implementation.

### Claude (2026-12-06T15:12:50)

The real data shows what the spec predicted. Aurora's open mean dips at D150 (31.90 → 27.44), but on the same users D150 is still above D120 (24.63 → 27.44). Next are the fixture tests and docs.

### Claude (2026-12-06T15:13:12)

I added the three commits to `feat/explore-notebook`, and all 196 tests pass (182 existing, 14 new). Nothing is pushed.

| Commit | What |
|---|---|
| `0785ec1` feat(evidence): Points.prior_mean with validation | Adds the new field, all `None` by default. It must be `None` at D7 and wherever the count is 0. Anywhere else it can be a finite number or `None`. Anything else raises `PointsError` (S-2). |
| `0ebc08b` feat(evidence): cohort_points fills prior_mean | At each horizon, `prior_mean` is the mean of the horizon before, taken over the users who reached this one (S-1). |
| `8f5efd7` test(fixtures): prior_mean in backtest and A/B mask; mark D6 implemented | Tests for S-3 and S-4, and the docs status updates. |

- **Tests:** in commits 1 and 2 I wrote the new tests first and saw them fail before writing the code. The two fixture tests in commit 3 passed straight away, because neither fixture needed a code change. They now guard against those behaviours breaking later.
- **Real data:** I ran the new code on the cohort. Aurora's overall mean drops from 31.90 at D120 to 27.44 at D150, but on the same users it rises from 24.63 to 27.44. That fits the spec's point that the dip comes from users leaving, not from real decline. Borealis's same-user values are also defined where the means go negative, as the spec says they should be.
- **Docs:** you didn't answer my question about the spec's status, so I set it from `draft` straight to `implemented`. D6 in `docs/decisions.md` now says the change is implemented but the segments haven't been re-scored yet. Tell me if you'd rather it read `ready` until the re-scoring is done.

**Next:** re-scoring each segment in section 2 of `notebooks/03_segment_by_segment.ipynb`. For each segment, I'd check whether same-user growth changes its decision model, and any segment that changes gets a new candidate judged by D7. Shall I start on that?
