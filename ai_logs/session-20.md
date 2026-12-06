## Session 20: 2026-12-05T14:42 UTC (5f5438b3)

### Me (2026-12-05T14:42:26)

Lets review https://github.com/rst0070/ltv-market-predict/pull/20 
how the tests are checking if it is aligning with the "existing methodology" ?

### Claude (2026-12-05T14:43:17)

I've read the tests, replayed the Baseline fit against every A/B reference segment, and checked how the reference labels relate to FTD counts. Here is how the tests line up with the brief.

## Short answer

Only **one test, AC-7, checks the code against the actual production methodology.** It compares the output to curves that production published. The other tests check the code against the spec's own reading of the brief, and their expected values come from that same reading. So the logic is consistent with itself, but it isn't independently checked.

## Each brief step and its test

| Brief step | Test | What the expected value comes from |
|---|---|---|
| 1. Observed curve from matured users, FTD ≥ 500 | AC-1: 500 users counts as reliable, 499 doesn't (`tests/test_baseline.py:64`) | The spec chose `>=`. Production data isn't checked. |
| 2. Monotonicity on the reliable points | AC-2: running max `[2,1,3,-1] → [2,2,3,3]` (`:77`) | The spec chose running max over PAVA. |
| 3. Linear fit with ≥ 4 points | AC-3 recomputes the line with `statistics.linear_regression`, a different routine from the hand-written `_ols`, so it does catch arithmetic bugs (`:87`). AC-4 checks that 3 points means no fit. | The spec chose a plain least-squares line on the monotone values, with horizon in days on the x-axis. |
| 4. Extrapolate, floor at 0 | AC-3, second half: all-negative input gives 0 (`:104`) | The spec's step order |
| 5. Final non-decreasing pass | AC-3, through its running-max loop | The spec |
| **Production gives the same numbers** | **AC-7**: feed in the published A/cobalt and A/aurora observed points, and the code must return the published extrapolations within 0.01 (`:161`) | **Production output** |
| Real Market C | AC-8: D360 = 74.41 / 7.11 / 26.43 / 58.09 | A snapshot of what this code outputs. It only catches regressions; it doesn't show the numbers are right. |

AC-7 is a strong test. Matching to within 0.01 confirms the published curves use an unweighted fit, a linear (not log) day axis, and all the reliable points rather than only the last few. A weighted or log fit would miss by a lot more than that.

## What AC-7 can't confirm

1. **Step 2 is never tested against real output.** The published observed points are already monotone, so running max, PAVA and doing nothing all give the same result in AC-7. The PR says this openly.
2. **The 500 threshold (step 1) is never tested against real output.** The AC-7 setup uses exactly 500 identical users and ignores the reference's `ftd_count`. So nothing shows that production used ≥ 500 to decide which points are observed.
3. **It tests 2 of the 5 extrapolated segments.** I ran the same fit on the rest myself, and they all reproduce:
   - A/aurora: max error 0.0074
   - A/borealis: 0.0047
   - A/cobalt: 0.0049
   - B/aurora: 0.0049
   - B/harbor: 0.0048

   That's an easy, free improvement: loop AC-7 over all five segments by reading the reference parquet, instead of hard-coding two.

## Something no test covers, and the data argues against

When a segment has too few reliable points, Baseline returns **17 × unavailable** (AC-4 / AC-5; it does this for ember, fjord, grove and harbor). The reference data shows production doing something different:

- **A/harbor:** all 17 horizons are labelled `observed`, and FTD drops to **30** by D360.
- **A/grove:** `observed` through D120 at FTD 38, with nothing after that.
- **B/borealis:** `observed` through D40 at FTD **4**.

So when production can't fit a segment, it seems to publish the raw observed curve rather than nothing. The brief's wording is conditional ("*When* a segment has enough reliable historical horizons…"), so this case is left open. The spec filled it by abstaining, and no test compares that choice against the reference. This matters for the benchmark: Baseline scores nothing on four Market C segments, where production would have output something.

## Suggestions for the review

- Extend AC-7 to all five extrapolated A/B segments. This is cheap.
- Ask the author whether abstaining on segments with no reliable points is meant to match production, since the reference shows the raw curve published. This is the one point that needs a human decision.
- Label AC-8 clearly as a regression snapshot, not an accuracy check.

Do you want me to post these as review comments on PR #20?

### Me (2026-12-05T14:45:02)

yes, post them as review comments
on top of that, do /pr-comment and post comments too

### Claude (2026-12-05T14:45:35)

Two reviewers are running in parallel, one checking against the repo's coding standards and one against the spec. While they work, I'm loading the comment-formatting skill.

### Claude (2026-12-05T14:45:37)

Formats loaded. Every line in this PR is new, so any line can carry an inline comment. Waiting on the two reviewers.

### Claude (2026-12-05T14:46:15)

The standards review is done and I spot-checked its claims. Now waiting for the spec reviewer.

### Claude (2026-12-05T14:47:53)

Before asking you to approve, I'll run the code I'm suggesting so I don't post anything that's broken.

### Claude (2026-12-05T14:48:11)

The review is drafted but **not posted yet**. Posting is visible to everyone on the PR, so I want your OK first. I ran every code snippet I'm suggesting against the PR (all 5 A/B segments reproduce, the 500-threshold test passes, and the extra AC-3 fixture holds at 10.0).

**Inline comments (12):**

| # | Where | Axis | Comment |
|---|---|---|---|
| 1 | `tests/test_baseline.py:161-172` | Spec | AC-7 checks 2 of the 5 extrapolated A/B segments. All 5 match within 0.01. Suggests one parametrized test that reads the reference parquet. |
| 2 | `src/ltv/strategies/baseline.py:75-80` | Spec | Baseline abstains on segments with fewer than 4 reliable points. The reference shows production publishing the raw curve instead (A/harbor, A/grove, B/borealis). Gives 2 options. **Mentions @rst0070** |
| 3 | `tests/test_baseline.py:117-119` | Spec | The AC-4 reason check uses B-4's "or", but the Contract says "and". If the min_points half of the reason is dropped, all tests still pass. **Mentions @rst0070** |
| 4 | `tests/test_baseline.py:175-187` | Spec | AC-8 only pins Baseline's own output, so it isn't evidence of matching production. Suggests a docstring that says so. |
| 5 | `tests/test_baseline.py:64-74` | Spec | Brief steps 1–2 are never checked against production data. Suggests a test showing the reference labels split exactly at 500. |
| 6 | `tests/test_baseline.py:87-106` | Spec | AC-3 never exercises the final running max. Suggests an extra fixture for it. |
| 7 | `tests/test_baseline.py:194-207` | Standards | AC-9 hand-writes a helper instead of using `pytest.raises`. Includes a one-click suggestion. |
| 8 | `tests/test_baseline.py:125` | Standards | Uses the literal `17` where `len(HORIZONS)` belongs. |
| 9 | `src/ltv/strategies/baseline.py:42-51` | Standards | `stats[n][0]` / `stats[n][1]` hide which value is the count and which is the mean. |
| 10 | `src/ltv/strategies/baseline.py:49-69` | Standards | Two running-max passes reuse the same `running` variable. |
| 11 | `src/ltv/strategies/baseline.py:14` | Standards | Suggests annotating `value: object`. |
| 12 | `src/ltv/strategies/baseline.py:40` | Standards | Nit: build `HorizonEstimate` with keyword arguments. |

**Review summary at the top of the review:**
- One line answering your question: only AC-7 checks against production output.
- Two findings that don't fit on a single line: the `observed` and `c_extrapolated` reasons are never tested, and `min_points=1` has no test.
- One summary line per axis: Spec has 7 findings, Standards has 6 (all judgement calls).

**Notifications:** the only person mentioned is **@rst0070** (you, the PR author), on comments #2 and #3. The review is posted as a plain comment, not an approval or a change request.

The full text is in `/private/tmp/claude-501/s/262613412540/scratchpad/pr20/review.json`. Should I post it, or do you want to change anything first? For example, I could drop the nits (#11, #12).

### Me (2026-12-05T14:48:41)

post

### Claude (2026-12-05T14:48:51)

I posted the review on PR #20. All 12 inline comments went through on the first try, so none had to be moved into the summary.

https://github.com/rst0070/ltv-market-predict/pull/20#pullrequestreview-6203715170

It's a plain comment, not an approval or a change request. Two comments mention @rst0070 and need a decision:
- **#2:** when a segment has fewer than 4 reliable points, should Baseline abstain as the spec says, or publish the raw observed curve as the A/B reference does?
- **#3:** does B-4's "or" or the Contract's "and" decide what the `unavailable` reason must contain?

### Me (2026-12-05T14:54:29)

- #2 - explain what happens if we go with "publish the raw observed curve"
- #3 explain again

### Claude (2026-12-05T14:55:06)

## #2: what changes if Baseline publishes the raw observed curve

The change applies only to segments with fewer than 4 reliable horizons. In Market C those are ember, fjord, grove and harbor. For each horizon where the segment still has users, Baseline would output the segment's mean as `observed`. For each horizon with no users, it would still output `unavailable`. No trend is fitted, so nothing is extrapolated.

Here is what that produces on the real Market C data. The values are the raw means, before any running max.

| segment | users at D7 → last horizon with users | raw means | what you'd publish |
|---|---|---|---|
| ember | 393 → 48 at D150 | 3.43, 2.94, 2.67, 0.52 … −1.94 (D90), −1.00, **18.61** (D150) | D7–D150 values, D180–D360 unavailable |
| fjord | 350 → 33 at D120 | −0.08, 3.35 … **30.10** (D60), 5.94, **44.42** (D120) | D7–D120 values, D150–D360 unavailable |
| grove | 70 → 6 at D120 | 2.01 … 3.91, −1.20, 5.30, 5.96 | D7–D120 values, D150–D360 unavailable |
| harbor | 19 → 5 at D360 | **−18.13**, −9.45 … −43.84, **−71.17** (D240–D360, 5 users) | all 17 horizons |

What this means:

1. **The horizons that matter most stay empty.** For ember, fjord and grove there is still no D360, D180 or D270 value. The change only fills early horizons, which are the ones we least need to estimate.
2. **The new values rest on very few users.** Fjord's D120 value comes from 33 users. Grove's D120 comes from 6. Harbor's late horizons come from 5. These are the cells the 500 threshold exists to filter out. Publishing them as `observed` gives them the same label as a mean over 15,000 users.
3. **You also have to decide about monotonicity.**
   - If you apply a running max as in B-2, fjord stays at 30.10 from D60 onward because of a 195-user spike. Harbor stays at **−18.13 for all 17 horizons**, because its first and highest value comes from 19 users.
   - If you skip the running max, the curves go up and down (fjord: 30.1 → 5.9 → 44.4), which breaks the brief's requirement that the cumulative curve never decrease.
4. **It changes the evaluation.**
   - Scenario fixtures score every segment at every horizon (`src/ltv/fixtures.py:85-88`), so these cells would become scored values instead of abstentions. The core contract has no scoring rule for abstaining yet (`core_contract.md:197`). Coverage goes up and accuracy on these segments probably gets worse.
   - The planned backtest only scores cells with at least 500 users today (`core_contract.md:206`). These four segments have none, so their output is never scored there either way.

   So I overstated it in comment #2: the choice matters for scenario fixtures and the final deliverable, not for the backtest.
5. **What it gains:** it matches the A/B reference more closely, since A/harbor, A/grove and B/borealis were published that way. If the benchmark is meant to be "what production would have shipped," that argues for this option.

**My recommendation:** keep abstaining, and add a line to the spec's Decisions noting that production publishes raw curves for these segments and Baseline doesn't on purpose. The raw values are too noisy to serve as a benchmark, and they leave the long horizons empty anyway. If you want to compare against what production would actually have shipped, add that as a separate setting, for example `Baseline(publish_unreliable=True)`, rather than changing the default.

## #3: the reason text for `unavailable`

The spec says two different things about what the reason must mention:

- **B-4** says it must name the reliable count and `min_points` **or** the FTD count and `min_ftd`, so either one is enough.
- **The Contract** says it must name the FTD count and `min_ftd` **and** state that fewer than `min_points` reliable points exist, so both are required.

Today's code writes both:

```text
"7 FTDs < min_ftd 500, and only 3 reliable points < min_points 4"
```

The test follows B-4 and passes if either half is there. If someone later shortens the reason to `"7 FTDs < min_ftd 500"`, the test stays green even though the Contract is broken. The spec reviewer checked this by deleting the second half and running the tests: all 9 still passed.

This can't cause a wrong number, since it only concerns the explanation text. It matters only if you rely on the reasons to explain why a cell is empty.

**My recommendation:** go with "and". The code already does it, so the fix is to change `or` to `and` in the test (`tests/test_baseline.py:119`) and update B-4's wording to match.

### Me (2026-12-05T15:01:32)

reply on each comment that i confirmed
2. keep abstining
3. use "and"

### Claude (2026-12-05T15:01:49)

I posted a reply on both comments.

- **#2: keep abstaining.** https://github.com/rst0070/ltv-market-predict/pull/20#discussion_r4811564622
  - The reply gives the reason: the raw curves rest on very few users and still leave D180–D360 empty.
  - It adds a to-do to note in the spec's Decisions that Baseline abstains here on purpose, even though the A/B reference publishes raw curves.
  - It also corrects my original comment, which claimed the choice affects the benchmark score. The planned backtest never scores these segments. Only the scenario fixtures count them, as abstentions.
- **#3: use "and".** https://github.com/rst0070/ltv-market-predict/pull/20#discussion_r4811564715
  - To-dos: change `or` to `and` in the test at `tests/test_baseline.py:119`, and update B-4's wording to match the Contract.
  - The implementation already writes both halves, so no code change is needed.

Both replies are posted from your account. I didn't resolve the threads; they stay open until those changes land.
