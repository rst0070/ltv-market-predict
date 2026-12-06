## Session 2: 2026-12-05T05:07 UTC (b5086c17)

### Me (2026-12-05T05:07:15)

In this session we are going to make REAEDME.md for this project.
for now, we will add overall guideline or structure for solving @data/ASSIGNMENT_BRIEF.md 

following is my approach of the problem. lets discuss to shape it, and finally make the README.
discussion first.

---

about overall approach - we are not gonna make fancy model. im not familiar with data science, and this is one of the interview process for AI engineer. so i will approach this problem as making structure to find solution with AI assistant in the way i can easily understand.
to do that, i will express the "logic" we need to find as code. and that will be how i discuss with ai about the solution

## 1. How to express the logic?
Input - All data
Ouput - Prediction for whole horizon of one segment in market C

we will have base structure (python ABC) for the contract about logic's action, and each approach (per segment) will implement it


## 2. How to check the logic?
I just said we will express the logic as code. then there are two parts we need to check - if the code works as intended, and if the logic is "good logic"

### integrity check
we are gonna make structured base abstruction that logic would be expressed and add tests for checking it

### the "good logic" check
actually it is hard, and we cannot find "absolute" way. we will use "case check".
later, i will use another ai agents to help me to find some possible traps in the data (such as whale in a segment), and will make fixtures for each segment which covers each case.
the fixture is complete market data for the segment, so we can compare the logic's result and the fixture - so we can check if the logic covers the case.

then how we are gonna make "good logic" based on this check result?
I think there are two things:
- the logic should be better than baseline logic ( "Existing methodology" in the ASSIGNEMNT_BRIEF ) - the better means basically covering more cases
- once we make fixtures and check logic which gives coverage rate or other metric, we can iterate enhancement logic on that

so every checking could be mechanical check once we make.

### Claude (2026-12-05T05:07:55)

Your approach is solid for this brief. Writing the logic as code gives you something concrete to discuss with an AI, test, and review, and it fits an AI-engineer interview. I'd push back on a few points before we write the README.

## 1. The logic contract

**I agree with:** an ABC with "all data in, one segment's curve out."

**Suggestion 1: return more than numbers.** The brief asks for each value's method and lets you leave a value blank if you say why. So the return value should be 17 records, one per horizon, not 17 floats:

```python
@dataclass
class HorizonEstimate:
    horizon: int                 # 7, 14, ... 360
    value: float | None          # None = deliberately unavailable
    source: Literal["observed", "c_extrapolated", "reference", "combined", "unavailable"]
    reason: str                  # "FTD=312 < 500", "fewer than 4 reliable points", ...
```

This makes the "explain your method" part something a test can check. For example, a test can assert that every `None` has a reason.

**Suggestion 2: keep shared prep out of the logic.** Every approach needs the observed VTD and FTD count per horizon, where a user counts only if `days_observed >= n`. That step has one right answer, so write it once, test it hard, and pass its result into the logic. The trap is real: the data dictionary warns that immature users still have values in the later-horizon columns.

**Suggestion 3: make strategies reusable, then assign them to segments.** Eight per-segment classes would repeat code and invite overfitting. A better shape is a few general strategies (Baseline, C extrapolation, A/B-shape-scaled-to-C, …) plus a small table that maps each segment to a strategy and gives the reason. The brief's "recommended approach by segment" then becomes that table.

## 2. Checking the logic: where's the truth?

**This is the main gap.** A fixture is only useful if you know the right answer, and Market C has no D360 truth. You could get expected values in three ways:

| Check type | Where the truth comes from | What it can prove |
|---|---|---|
| **a. Integrity tests** | Rules in the brief | The maturity filter, the 500 threshold, monotonicity, the zero floor, 17 outputs |
| **b. Case/behaviour fixtures** (your idea) | You design it, e.g. synthetic data with a whale | Behaviour such as: "with <4 reliable points it doesn't extrapolate", "a whale gets reported, not silently dropped". **The tests check properties, not exact numbers.** |
| **c. Backtest** | Real data with part of it hidden | Accuracy: does the logic predict hidden horizons well? |

On (b): if an AI invents the trap *and* the expected answer, and you then tune the logic until it passes, you've only tested your own assumptions. That's fine for checking behaviour but not for claiming accuracy. Keep the two separate in the README.

On (c): the user-level data allows a cheap backtest. Move the snapshot back k days (`days_observed - k`), rerun the logic, and compare its predictions with what is observed today. A/B observed points with FTD ≥ 500 can also be held out. It only covers short horizons for C, but it uses real data, which (b) can't.

## 3. What "better than baseline" means

"Covers more cases" needs a sharper definition. A logic that fills more horizons with wrong numbers is worse, and the brief says leaving values blank is acceptable. I'd use:
- **Behaviour:** the share of case fixtures where the logic does the right thing, which includes abstaining correctly.
- **Accuracy:** backtest error compared with the Baseline strategy.

Implement the Baseline as the first strategy. It's your comparison point, and A/B were processed with it, so you also understand what you're borrowing.

## 4. Things the brief asks for that the structure should plan for now

- **Whale sensitivity:** you have to *quantify* the effect, not just handle it. A small helper like `with/without top-N users → curve delta` that the notebook calls would do.
- **Notebook:** keep it thin. It imports the package, runs the strategies, plots, and holds the explanations.
- **AI prompt log:** start `PROMPTS.md` (or a `prompts/` folder) now. Since they're assessing how you validate AI output, your test suite is that evidence, and the README can say so directly.

## Questions before I draft the README

1. **Per-segment classes or reusable strategies plus an assignment table?** I recommend strategies.
2. **Should the backtest (c) be part of the "good logic" check, or do you want to rely on case fixtures only?** I recommend both, kept separate.
3. **Will the case fixtures be synthetic (generated with known traps) or slices of real C data?** This decides what the tests can assert.
4. **Layout:** is a `src/` package + `tests/` + `notebooks/` + `PROMPTS.md` OK, or do you want something lighter?

### Me (2026-12-05T05:17:13)

decisions:
1. right way is  reusable strategies 
2. explain about the backtest again. is it just testing with real value? (real value vs prediction)
3. what im thinking about the fixture is that - keep the known part, and we only fill the unknown parts of the market C data. - so i will also add codebase level test that if market C's existing data is same in the fixtures. and only the part (the blank part) is the target to generate
4. yes thats okay

### Claude (2026-12-05T05:17:33)

## 2. Backtest

Yes, it compares real values with predictions. The point is how you get real values that the logic hasn't seen:

```
Today's snapshot:     user X has days_observed = 100  → D7…D90 are real

Pretend snapshot      days_observed' = 100 - 40 = 60
moved back 40 days:   → logic sees D7…D60 only
                      → logic predicts D90
                      → compare with the real D90 we hid
```

Because the data is user-level, you can simply subtract k from `days_observed`. Then:
1. Recompute the observed table from that earlier view. Fewer users count as mature, so FTD counts are lower.
2. Run a strategy and get its predictions.
3. Compare them with the values observed **today** at horizons that are reliable today (FTD ≥ 500).

Limitation: you can only score horizons C already observes reliably, so this mostly tests short-to-mid horizons. It can't tell you whether D360 is right. Its value is that everything in it is real data.

## 3. Your fixture idea

Your idea and the backtest fit the same frame:

```
Fixture = (C data as of a snapshot,  truth for the hidden/unknown part)

  Backtest fixture:   known = C shifted back k days    truth = real C (today)
  Scenario fixture:   known = real C (today, as-is)     truth = generated future
```

So one evaluator can run both: give the strategy the known part, compare its output with the truth. Your test that "the known part equals the real C data" belongs in the codebase and works for both types.

**One risk to handle explicitly:** in a scenario fixture, the truth is whatever the generator assumes. For example, if you fill the future using Market A's curve shape, the "scale A to C" strategy wins by construction. That doesn't make it a better logic, because the fixture was built that way.

**Mitigation:** for each segment, generate **several scenarios with different futures**, not one. For example:
- follows A's shape
- follows B's shape
- flattens early
- a whale appears in the immature users

The question then becomes "which strategy stays acceptable across plausible futures?" instead of "which one matches my one guess". That's an honest robustness check, and it fits the brief's request to explain uncertainty: the spread across scenarios *is* the uncertainty.

**Detail to fix now:** fill at **user level**. For a user with `days_observed < n`, generate their `vtd_dn` values. Leave existing observed values untouched. The true curve is then the mean over all users at every horizon. This keeps whales, negative values and the user mix realistic. It also makes your "known part unchanged" test exact: every cell with `days_observed >= n` must match the original.

## Summary of decisions so far

| Item | Decision |
|---|---|
| Logic | Reusable strategies (ABC) returning 17 `HorizonEstimate`s + a segment → strategy table with reasons |
| Shared prep | One tested function computes the observed table (maturity filter, FTD count) |
| Integrity | Unit tests for rules (maturity, 500 threshold, monotonicity, zero floor, output shape) |
| Fixtures | Backtest (real truth, short horizons) + scenario fills (synthetic future, several per segment), both scored by one evaluator |
| Fixture guard | Test that the known cells are identical to the real C data |
| Baseline | Existing methodology = first strategy, used as the comparison |
| Layout | `src/` + `tests/` + `notebooks/` + `PROMPTS.md` |

**One last question:** who designs the scenario futures? I suggest the AI agents *propose* scenarios based on the A/B shapes and C's data, and you approve each one before it becomes a fixture. The README would record that approval step as the "validating AI output" part.

If that works, I'll write the README next.

### Me (2026-12-05T05:19:14)

yes, AI proposes and I approve but readme doesnt mention detail way of it since i will explore the way. write the README

### Claude (2026-12-05T05:19:44)

I've written `README.md` in the project root, covering everything we decided:

- **Approach:** the logic is written as code and used as the basis for discussing it with AI. Every claim about the logic has to come from something that runs.
- **Shared preparation:** one tested function builds the observed table, applying the maturity filter and the 500-FTD threshold. Strategies don't reimplement it.
- **Strategy contract:** every strategy uses one base class and returns 17 per-horizon results. Each result has a value, a source label, and a reason; a blank value always has a reason. Strategies are reusable, and a table assigns one to each segment, with a reason.
- **Baseline:** the existing production method from the brief is the first strategy and the benchmark the others must beat.
- **Checks:**
  - Integrity tests check the rules.
  - Fixtures come in two kinds: backtest and scenario. One evaluator scores both.
  - A guard test checks that a scenario fixture's known cells are identical to the real Market C data.
  - Each segment gets several scenarios, and the spread across them is reported as uncertainty.
- **AI proposes, I approve:** stated only as a principle, with a note that the process is still being worked out.
- **"Better":** accuracy, plus handling cases correctly, including leaving a value blank when that's right. Filling more horizons doesn't count as better on its own.
- **Deliverables and layout:** mapped to `notebooks/`, a summary document, and `ai_logs/`.

I used `ai_logs/` for the prompt record instead of the `PROMPTS.md` we discussed, because your `.gitignore` already has `ai_logs/raw/`. Tell me if you meant something else by that folder.

Nothing is committed yet.

### Me (2026-12-05T05:20:58)

good. commit and push

### Claude (2026-12-05T05:21:09)

I committed `README.md` and pushed it to a new branch, `docs/readme-structure`, not to `main`. I branched off because pushing straight to `main` is something I avoid unless you say so.

You can open a pull request here: https://github.com/rst0070/ltv-market-predict/pull/new/docs/readme-structure

If you'd rather have it on `main` directly, I can merge it into `main` and push.
