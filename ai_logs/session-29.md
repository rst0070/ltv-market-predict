## Session 29: 2026-12-06T09:42 UTC (588997a1)

### Me (2026-12-06T09:42:20)

We are building @notebooks/03_segment_by_segment.ipynb 
for this project - deeply read @README.md and @data/ 

but the thing is that i couldnt think about how we are going to make the decision model to make "no prediction is possible" output well.

for now, i designed to fit the model anyway. lets discuss about this.
research on internet and the data too

this is only discussion. not code change

### Claude (2026-12-06T09:42:36)

Reading the rest of notebook 03 (dune → grove, summary) before looking at the data.

### Claude (2026-12-06T09:44:20)

Strong signal. One more check: whether a simple "is C's thin data consistent with the reference level" test separates ember / fjord / harbor, and where each segment's last sign-determined C point is.

### Claude (2026-12-06T09:45:17)

The underlying problem is that the evaluator can't reward a blank, so your decision model never really chooses "no prediction". It only ends up there when nothing could be tested. The data already contains what you need to make abstaining a real decision. Nothing in the repo was changed; the scratch scripts are in `/private/tmp/claude-501/s/217091681897/scratchpad/`.

## 1. Why "no prediction" is hard in the current design

**A blank can never win.** `curve_scores` gives any curve with a blank horizon NaN (`src/ltv/evaluate.py:102`), and acceptance needs a lower WAPE. So no evidence can ever favour abstaining. In notebook 03, "unavailable" only appears by default:

| segment | why it's blank today | is that a decision? |
|---|---|---|
| fjord, grove | the candidate couldn't be tested, so Baseline's blank was kept | no: "can't test" got mixed up with "can't estimate" |
| ember | the candidate was accepted on the A/B mask alone; its C backtest (0.98) was compared against nothing | no: a fit was published without its own check |
| aurora D270+, cobalt D180+ | "Baseline's line, pending owner decision" (rule 6) | postponed, and it is the same question |

**The 500 rule counts users. It doesn't measure precision.** Relative standard error (SE / |mean|) of C's means:

| cell | users | rel. SE | reading |
|---|---|---|---|
| aurora D180 | 615 | 0.27 | passes 500 |
| ember D7 | 393 | 0.32 | **fails 500, yet about as precise as aurora D180** |
| borealis D150 | 1080 | **7.55** | **passes 500, sign unknown** |
| cobalt D150 | 643 | 1.25 | passes 500, sign unknown |

With heavy-tailed VTD, 500 users doesn't guarantee a usable mean, and fewer than 500 doesn't mean useless. Actuarial credibility theory gives a full-credibility standard of n ≥ 1082·CV² (mean within ±5% with 90% probability). For C that works out to 50k–500k users, so nothing in C is "fully credible". The 500 rule is a yes/no version of that idea.

## 2. A frame for abstaining: Chow's reject option

The selective-prediction literature has a standard rule: **abstain when the expected error of the estimate is above the cost of abstaining, c**. That splits your problem in two:

1. **The value**: the best estimate at the horizon. Your strategies already do this, scored by WAPE.
2. **Publish or not**: is the expected error at this horizon below c? This is a separate **gate** with its own evidence.

Both inputs can be measured.

### (a) Expected error grows with extrapolation distance (measured on the A/B mask)

Baseline on all A/B mask cells, binned by horizon ÷ last known horizon:

| distance | cells | median APE | 80th pct | share off by >50% | median signed |
|---|---|---|---|---|---|
| 1–1.5× | 94 | 0.10 | 0.21 | 3% | +0.04 |
| 1.5–2× | 109 | 0.16 | 0.33 | 7% | +0.09 |
| 2–3× | 103 | 0.21 | 0.44 | 11% | +0.11 |
| 3–4× | 59 | 0.28 | 0.49 | 20% | +0.19 |
| 4–6× | 58 | 0.32 | 0.59 | 26% | +0.21 |
| 6–13× | 57 | 0.42 | 0.82 | **42%** | +0.33 |

APE is the absolute error as a share of the true value; signed is the same with its sign (+ = too high). The error rises steadily and the overshoot grows with distance. This table is a calibration curve: it tells you, from the data, how far out a method is defensible. It also bears on pending rule 6. Aurora's D360 is 2× its last reliable horizon (D180), where the A/B mask shows a median error of 0.16, so keeping the line there has evidence behind it.

Caveat: A/B points are already-smoothed production output, so this table is **optimistic** for C.

### (b) Expected error depends on how well the anchor's level is known

Distance has to be measured from the last horizon whose sign is clear (|mean| > 2·SE), not from the last horizon with 500 users:

| segment | last ≥500 horizon | last sign-clear horizon | distance to D360 |
|---|---|---|---|
| aurora | D180 | D180 | 2× |
| dune | D210 | D210 | 1.7× |
| cobalt | D150 | **D60** | 6× |
| borealis | D150 | **D40** | 9× (worst bin) |

So borealis's D360 (13.7) effectively rests on a D30–D40 level, which the running max hides. The gate would make that visible.

### (c) For reference-only segments: does C's thin data contradict the reference?

z = (C mean − reference level) / SE. This isn't proof of a match. It only checks for a contradiction.

- **ember:** consistent from D14 to D150 (|z| ≤ 2). Its z of 2.21 at D7 is one out of 10 horizons, about what chance gives. **Borrowing passes.**
- **fjord:** D90 z = **−3.7** (C 5.9 vs B 41.7). **Borrowing fails.** Today's rejection becomes a rule instead of a default.
- **harbor:** z = −2.0 to −2.7 from D150 (C negative, B positive). **Borrowing fails.**
- **grove:** no reference point with ≥ 500 FTDs, so **no evidence: unavailable.**

Watch the power: with few users, "not contradicted" is weak. The gate also needs a minimum precision before it can pass, for example a 95% interval narrower than the reference level. That keeps harbor (n = 19, ±42) from passing just because the test can't detect anything.

## 3. A proposed decision ladder per horizon

```
1. C point reliable AND sign clear          -> observed
2. else candidate = strategy's estimate, then gates:
   G-level     anchor sign clear; for borrowing: C does not contradict the reference
               (z test) and C is precise enough for the test to mean something
   G-distance  expected error at (horizon / anchor horizon), from the calibration
               table for this method, <= c
   pass -> value + reason;  fail -> unavailable, reason = the failing gate + its number
```

Today that roughly gives the following (my reading, not yet run as code):

| segment | outcome |
|---|---|
| aurora, dune | values to D360 (distance ≤ 2×) |
| ember | reference values (consistency passes) |
| cobalt | values to about D240; later horizons depend on c (6× distance) |
| borealis | gate fails on distance from D40 → long horizons unavailable, unless the owner accepts the D30–D40 anchor |
| fjord, harbor | unavailable: the reference is contradicted by C |
| grove | unavailable: no evidence |

## 4. Scoring abstention so the tests can judge it

Replace NaN with a priced blank:

```
cost-WAPE = ( Σ|est − truth| over valued cells  +  c · Σ|truth| over blank cells ) / Σ|truth|
```

Report **coverage** (the share of cells with a value) next to it. Then:

- It equals today's WAPE when nothing is blank.
- Blanking is never free, and never forbidden.
- Rule 4 can accept a "blank past D240" variant when it truly lowers cost. For example, ember's C backtest of 0.98 would lose to a blank at c = 0.5, though that rests on 48 users.
- The thresholds are calibrated on fixtures, where truth exists, and then applied to today's C, where it doesn't. You can't validate a blank on the cell you blank, because that cell has no truth by definition. This calibrate-then-apply step is the honest way around that.

## 5. Decisions that are yours

1. **The value of c.** It is a business number: what a blank costs downstream compared with a wrong value. If planners fall back to 0, a blank costs about 1.0. "Anything more than 50% off is worse than nothing" gives c = 0.5. Also choose which statistic the gate compares to c (median or 80th percentile). With c = 0.5 and the 80th percentile, the cutoff on distance is about 4×.
2. **Should `Points` carry a standard deviation?** G-level and the consistency test need SE. It's an aggregate, not user data, and the A/B side has no SE (only FTD counts). It still touches the pending rule 6 input decision.
3. **The gate should be shared code, not one file per segment.** Your rule 3 keeps segment logic separate. But "when do we say no" must be one rule for all eight segments, or the summary can't defend it.

Overall: drop "fit anyway", keep fitting the best estimate, and add a separate gate whose thresholds come from the distance calibration and the consistency test, scored with cost-WAPE plus coverage. Small changes, and each blank traces back to a number.

Sources:
- [Chow cost model and reject rule (arXiv 2508.07556)](https://arxiv.org/pdf/2508.07556)
- [Optimal strategies for reject-option classifiers (arXiv 2101.12523)](https://ar5iv.labs.arxiv.org/html/2101.12523)
- [Cost-based and bounded formulations are equivalent (arXiv 2210.10703)](https://arxiv.org/pdf/2210.10703v2.pdf)
- [Risk–coverage / SelectiveNet (arXiv 1901.09192)](https://arxiv.org/pdf/1901.09192v3)
- [Selective time-series forecasting (arXiv 2606.23448)](https://arxiv.org/pdf/2606.23448)
- [SOA credibility study note](https://www.soa.org/Files/Edu/2018/2018-stam-22-18.pdf)
- [Frees, Credibility chapter](https://users.ssc.wisc.edu/~ewfrees/ActuarialRegression2009/C18Cred.html)
- [Boor, credibility complements (CAS)](https://casact.org/sites/default/files/2021-07/Credibility-Overall-Rate-Boor.pdf)
- [Mobile Dev Memo: how much data is needed to predict LTV](https://mobiledevmemo.com/much-data-needed-predict-ltv/)
- [GameAnalytics on short-window LTV fits](https://gameanalytics.com/?p=2499)
- [AppsFlyer: LTV modelling pitfalls](https://www.appsflyer.com/blog/measurement-analytics/overcoming-ltv-modeling-pitfalls/)

### Me (2026-12-06T09:46:45)

explain in simple way again - how we can reward that action

### Claude (2026-12-06T09:46:56)

Right now a blank scores **"not scored"**, so it can never beat a number. To reward a blank when it's the right call, **give it a fixed price** instead.

## The rule

For every hidden cell in a fixture:

- **If the strategy gives a number**, the cost is how far off it is: `|estimate − truth|`.
- **If the strategy leaves it blank**, the cost is a fixed share of the truth: `c × |truth|`.

Add these up over the curve and divide by `Σ|truth|`, as WAPE does now. That's the curve's score, and lower is better.

`c` is the price of saying "I don't know." With `c = 0.5`, a blank always costs like being 50% off.

## What that does

| what the strategy did at a cell | cost |
|---|---|
| a good number (10% off) | 0.1, **beats a blank** |
| a bad number (120% off) | 1.2 |
| blank | 0.5, **beats the bad number** |

So:

- **Guessing when you're good wins.**
- **Blanking when you'd be badly wrong wins.**
- **Blanking everything never wins outright.** It always costs 0.5, so a decent strategy beats it, and you can't win by staying silent.

## Small example: one curve, three hidden horizons

Truth: D210 = 40, D270 = 50, D360 = 60, so `Σ|truth|` = 150.

| strategy | D210 | D270 | D360 | score |
|---|---|---|---|---|
| A: always guesses | 44 (off 4) | 70 (off 20) | 110 (off 50) | (4+20+50)/150 = **0.49** |
| B: guesses D210, blanks later | 44 (off 4) | blank (0.5×50 = 25) | blank (0.5×60 = 30) | (4+25+30)/150 = **0.39** ✅ |
| C: blanks everything | blank (20) | blank (25) | blank (30) | 75/150 = **0.50** |

**B wins.** It answered where it was good and stayed quiet where it would have overshot. Today's evaluator would mark B "not scored" and choose A.

## The rule a strategy follows

> **Give a number only if you expect it to be off by less than `c`. Otherwise leave it blank.**

To know where that happens, look up the expected error from what we measured on the A/B mask. The error grows the further you go past the last supported point: about 0.10 just past it, about 0.42 at more than 6×. A strategy blanks wherever its expected error is above `c`.

## The one thing you have to choose

**`c`, the price of a blank.** Ask what the business does with a blank:

- **If a blank makes them use 0**, it's as bad as being 100% off, so `c ≈ 1.0`, and blanks are rare.
- **If a number more than 50% off would mislead them more than nothing**, then `c ≈ 0.5`, and blanks are more common.

Next to the score, also report **coverage**, the share of cells that got a number. Then "we left D300–D360 blank" is always visible.

### Me (2026-12-06T09:52:50)

so the problem is how we gonna decide the value `c` . we cannot ask anyone. we need to decide here.

so i think we can make some narrative about this information - like defining business value of this prediction (loss , and gain from it) then decide the C value.

i think we can get some hint from how baseline logic works - @data/README.md 
it uses running max.

### Claude (2026-12-06T09:54:15)

Two corrections before the idea. The running max is in **ASSIGNMENT_BRIEF.md** ("Existing methodology", step 2); `data/README.md` only lists the files. And the running max alone can't give you `c`. It tells you how the curve is *read*, not how much an error *costs*. Production does reveal a price, though, through another rule: the **500-FTD threshold**. Here is a narrative that uses both.

## The story: what the curve is for

A segment's VTD curve answers one question: **how much can we afford to pay to acquire a user in this segment?** Each published cell has one of three outcomes:

| outcome | what happens to the business | how bad |
|---|---|---|
| **too high** | we overpay for users who are worth less | real cash lost |
| **too low** | we underbid and miss some good users | lost profit, usually smaller |
| **blank** | the segment gets no number at this horizon, so it isn't scaled on a guess | we miss growth we can't prove |

## What production's rules reveal

Production made three choices that show its preferences.

**1. Running max and the zero floor: the curve is read as "never goes down".**
A cumulative curve that falls looks broken to whoever uses it, so production holds the previous value. That tells us what a blank turns into downstream: whoever reads the curve keeps the last published value. So a blank is not "nothing". It is a **conservative hold**, which is Flat. That matches the README's line "Flat is the floor".

**2. The 500-FTD rule: how much error production already accepts.**
Production calls a mean "reliable" once 500 users have matured, and publishes it as observed. So whatever error a mean on about 500 users has is error the business already lives with. We can measure it on C, for cells near 500 users whose sign is clear:

| cell | users | relative SE |
|---|---|---|
| aurora D180 | 615 | 0.27 |
| dune D150 to D210 | 643 to 766 | 0.26 to 0.34 |
| median, cells near 500 | | **0.32** |

The typical error of a mean is about 0.8 × SE (assuming normal sampling noise), so **a just-reliable observed point is typically about 25% off**. Production publishes that without comment.

**3. Fewer than 4 reliable points → unavailable.**
That is production's only abstain rule. It looks at the count of points and never at how far the line is stretched.

## Deriving c

> **c = 0.25: we never publish an estimate that we expect to be worse than what production already accepts as "observed".**

This is not invented. It is production's own tolerance, read off its own threshold, so the argument is one of consistency: *an extrapolated value should be no less trustworthy than the weakest value we already call observed.*

## What c = 0.25 does

Baseline's typical error by distance on the A/B mask, from earlier:

| distance past the last trusted point | 1–1.5× | 1.5–2× | 2–3× | 3–4× | 4–6× | 6×+ |
|---|---|---|---|---|---|---|
| typical error | 0.10 | 0.16 | 0.21 | **0.28** | 0.32 | 0.42 |
| publish? | ✅ | ✅ | ✅ | ❌ | ❌ | ❌ |

**Rule: extrapolate up to 3× the last trusted horizon; beyond that, unavailable.** Here "trusted" means 500 users and a clear sign.

Applied to today's C (my reading, not yet run as code):

| segment | last trusted point | published to | blank |
|---|---|---|---|
| aurora | D180 | D360 | none |
| dune | D210 | D360 | none |
| cobalt | D60 | D180 | D210–D360 |
| borealis | D40 | D120 | D150–D360 |
| ember | reference (A/B mask 0.14 < 0.25) | D360 | none |
| fjord, harbor | none (the reference contradicts C) | nothing | all |
| grove | none | nothing | all |

## How to defend it in the write-up

- **One assumption, clearly stated:** a published value must be at least as accurate as a 500-FTD observed mean.
- **One sensitivity check:** with c = 0.35 the cutoff moves to 4×, and only cobalt's D210–D240 changes. If the conclusions barely move, the choice of c doesn't drive them.
- **Running max gives the meaning of a blank:** "if a number is needed, the last published value holds". Each blank's reason can say that.
- **Scoring:** a blank costs `0.25 × |truth|` in the evaluation, the same c, so the gate and the test agree.

One honest weak spot: the error table comes from the A/B curves, which production has already smoothed. C's real errors will be larger, so the 3× cutoff is an **upper bound**. That pushes toward blanking a little more, not less.

### Me (2026-12-06T10:02:17)

i dont get how the three rules become `c = 0.25`. explain again

### Claude (2026-12-06T10:02:27)

They don't, and I made it sound as if they did. **Only one of the three rules gives the number.** The other two are background.

| rule | does it give the 0.25? | what it actually gives |
|---|---|---|
| running max | no | what a blank means downstream: the last value is held |
| fewer than 4 points → blank | no | shows production's only abstain rule counts points and ignores distance |
| **500-FTD threshold** | **yes** | the 0.25 |

## How the 500 rule becomes 0.25, step by step

**Step 1. Production chose a line.**
Below 500 users, a mean is "not reliable". At or above 500, production publishes it as a real value.

**Step 2. A mean on about 500 users is still not exact.**
Users differ a lot, so the average of 500 of them wobbles. The standard error says by how much. On C, for cells near 500 users with a clear sign:

- aurora D180 (615 users): the SE is 27% of the mean
- dune D150–D210 (643–766 users): 26–34%
- median near 500: **about 32%**

**Step 3. Convert the wobble into a typical error.**
If an estimate wobbles with SE = 32%, its average distance from the true value is about 0.8 × 32% ≈ **25%**. The 0.8 comes from normally distributed sampling noise. So a point production publishes as "observed" is typically 25% off.

**Step 4. Production accepts that.**
It publishes those points as-is, with no warning. So 25% off is an error the business already treats as good enough.

**Step 5. Hold every estimate to the same bar.**

> If production accepts values that are typically 25% off, an extrapolated value that is typically 25% off or better is fine to publish. One expected to be worse should be blank.

So **c = 0.25** means: as good as the weakest value production already calls observed.

## In one sentence

The 500 rule says "this precision is enough". On C's data that precision works out to about 25% typical error, so 25% becomes the bar for every value we publish.

## Where this is weak

- **Step 3 assumes normal noise.** C has whales, so the real error at 500 users varies by segment. Borealis D180 (496 users) has an SE of 232%.
- **The 0.32 comes from only 2 segments** (aurora and dune), the ones with clear-sign cells near 500 users.
- **Production probably never chose 500 for this reason.** We are reading a tolerance into the threshold, not reporting one production stated.

That's why the write-up should state c = 0.25 as an **assumption**, and show that c = 0.35 changes little (only cobalt D210–D240).

### Me (2026-12-06T10:09:18)

i think the three rules are like gating rule - just like how we are treating baseline on the notebook (at least the new logic performs as baseline)

so instead of using constant for calculating cost of blank, can we make curve for the "cost of blank" than give that?
maybe it is just giving cost of the baseline?

### Claude (2026-12-06T10:09:56)

Pricing a blank at Baseline's error works as a gate: the new logic can never score worse than Baseline. But it can't produce the "no prediction" output you're after. It turns every blank back into Baseline's number.

## Why: a blank priced at X behaves exactly like X

Say a blank costs whatever Baseline's error is at that cell. Take one cell where Baseline is badly wrong:

| truth = 50 | output | cost |
|---|---|---|
| Baseline | 110 | 60 |
| new strategy gives a number | 90 | 40 |
| new strategy leaves it blank | blank | 60 (Baseline's price) |

- **Blank vs Baseline's number:** the same cost, 60. The test can't tell them apart.
- **Blank vs the strategy's own number:** 60 vs 40, so the number wins.

So a blank is never better than just outputting Baseline's value, and outputting the value at least gives the user a number. The test would never pick a blank, except where Baseline itself is blank. That's exactly where the notebook is today: fjord and grove are blank only because Baseline is.

The same happens with any price taken from a predictor's error:

| blank priced at | a blank becomes |
|---|---|
| Baseline's error | Baseline's value with a label on it |
| Flat's error | Flat's value with a label on it |
| a predictor's error, any predictor | that predictor's value |

The price only creates a real choice when it doesn't depend on any predictor: a **fixed tolerance**, such as "a published value must be about 25% accurate". Then a blank wins wherever **every** available number is expected to be worse than that.

## Second problem: Baseline has no price where it matters most

For ember, fjord, grove and harbor, Baseline is blank, so it has no error to borrow. Those are the segments where the "no prediction" decision matters most.

## Your idea still belongs, as layer 1 of two

Keep your idea as the gate for **which number**, and add a second, separate gate for **whether to publish it**:

```
Layer 1  WHICH VALUE   new strategy must not be worse than Baseline   <- your gate, as in the notebook
Layer 2  PUBLISH IT?   chosen value's expected error ≤ tolerance       <- the "no prediction" decision
```

The curve you want is real, and it belongs in layer 2. It is the **expected-error curve of the chosen method**, by distance from the last trusted point, set against a flat tolerance line:

```
expected
error
0.42 |                                   ●   Baseline's error curve
0.32 |                          ●            (A/B mask, measured)
0.28 |                 ●
0.25 |- - - - - - - - - - - - - - - - - - -  tolerance (the 500-FTD precision)
0.21 |        ●
0.16 |    ●
0.10 | ●
     +--------------------------------------
       1.5×  2×   3×   4×   6×   13×   distance
                  ↑
          publish left of here, blank right of it
```

The crossing point (about 3×) is the cutoff. The curve comes from the data and the tolerance comes from production's 500 rule.

## How each layer is tested

| layer | question | test |
|---|---|---|
| 1 | is this number at least as good as Baseline's? | median WAPE vs Baseline, as now |
| 2 | do the blanks fall on the bad cells? | on the fixtures: error of **published** cells ≤ tolerance, and Baseline's error on **blanked** cells clearly above it, plus coverage |

Layer 2 needs no price for a blank. It checks that the gate separates good cells from bad ones, which is how selective prediction is normally scored (risk vs coverage).

**In short:** pricing a blank at Baseline's error makes a fair "is it better than Baseline?" gate, but every blank turns back into Baseline. "No prediction" needs a fixed bar that no predictor sets, and the error-vs-distance curve shows where each segment crosses it.

### Me (2026-12-06T10:13:31)

so your suggestion is like - use current approach (keep the 03 notebook which is making decision models work at least as baseline) then introduce gating rule to drop some cells.
right?

### Claude (2026-12-06T10:13:39)

Yes. Keep notebook 03 as it is (each segment's model has to be at least as good as Baseline), then run **one shared gate** on the chosen curve that can only blank cells.

```
segment strategy (03, unchanged)  ->  chosen curve  ->  GATE  ->  published curve
     "which number"                                    "publish it?"
```

## What the gate can and can't do

- **It can only blank.** It never changes a value, so nothing from notebook 03 is undone.
- **It is one rule for all eight segments**, unlike the per-segment strategy files. "When do we say no" has to be consistent across segments.
- **Each blank's reason names the check that failed and its number**, for example "D240 is 4× past the last trusted point (D60); expected error 0.28 > 0.25".

## The checks inside the gate

| check | blanks a cell when | today it hits |
|---|---|---|
| **distance** | the cell is more than ~3× the last trusted horizon (500 users and a clear sign) | cobalt D210+, borealis D150+ |
| **contradiction** | a borrowed reference level is contradicted by C's own thin data (z test) | fjord, harbor |
| **no evidence** | there is no trusted C point and no usable reference | grove (already blank) |

## How the gate is tested

It gets its own test, separate from the WAPE comparison with Baseline. On the fixtures, published cells should have error at or below the tolerance, and blanked cells should be the ones where the number would have been bad. Report coverage alongside.

One choice changes today's results. "Trusted" means **500 users and a clear sign**, not 500 users alone. That is what blanks borealis from D150 and cobalt from D210: both have cells with 500+ users whose mean can't tell positive from negative. If you'd rather keep the plain 500 rule, those two segments mostly stay published.

### Me (2026-12-06T10:16:29)

explain the gating logic again. deeply investigate the reasonings behind it again then suggest

### Claude (2026-12-06T10:17:11)

I'll recheck each piece against the data rather than restate it: whether distance really predicts error, whether "trusted" and the tolerance hold together, and whether borrowing a level from another market is ever safe.

### Claude (2026-12-06T10:18:21)

I rechecked every piece against the data. Some of what I said before doesn't hold up, so here is the gate again, with the reasoning tested piece by piece and corrections marked.

## What the gate has to answer

For each cell of a segment's chosen curve: **is there enough evidence behind this number to defend it?** "Enough evidence" breaks into three smaller questions:

1. **Is there any evidence at all?** A trusted C point, or a reference level we have reason to borrow.
2. **Is the starting level known?** The trusted point the curve is built from.
3. **How far is the number stretched from that level?**

## Piece by piece

### A. Distance: does error really grow with distance?

**It holds.** Error rises with distance at every cutoff, not just pooled together:

| cutoff | 1–2× | 2–3× | 3–4× | 4–6× | 6×+ |
|---|---|---|---|---|---|
| D30 | 0.14 | 0.29 | 0.31 | 0.26 | 0.42 |
| D60 | 0.14 | 0.19 | 0.23 | 0.34 | – |
| D90 | 0.11 | 0.18 | 0.31 | – | – |
| D120 | 0.11 | 0.23 | – | – | – |

**Two corrections to what I told you:**

1. **I compared unlike statistics.** The 0.25 tolerance is a *mean* error, but I set it against the *median* curve. Like for like:

   | distance | 1–2× | 2–3× | 3–4× | 4–6× | 6×+ |
   |---|---|---|---|---|---|
   | median | 0.13 | 0.21 | 0.28 | 0.32 | 0.42 |
   | **mean** | 0.18 | **0.27** | 0.33 | 0.41 | 0.57 |

   With the mean, the cutoff is **2×, not 3×**. A small change in method moves the cutoff a lot.

2. **The pooled curve hides big differences between segments.** At 2–3×:

   | segment | median error at 2–3× |
   |---|---|
   | iris | 0.11 |
   | ember | 0.16 |
   | aurora | 0.21 |
   | dune | 0.36 |
   | harbor | 0.38 |
   | fjord | 0.51 |

   So one cutoff for everyone is rough.

### B. The tolerance c = 0.25: does it hold?

**It's the weakest link.** I said "production's 500 rule implies about 25% error". But the points production accepts have relative SE anywhere from **0.21 to 7.55**. Hold *observed* points to the same 0.25 bar and even aurora D120 fails (relative SE 0.37, expected error about 0.30). The 500 rule counts users; it doesn't imply one precision, so a c read off it is arbitrary somewhere between about 0.2 and well above 1.

**Consequence: no blank should depend on picking c exactly.** Blank only where any reasonable c (≤ 0.5) agrees. That's beyond about 6×: mean error 0.57, and 42% of cells off by more than half.

### C. The trusted anchor (500 users and a clear sign): does it hold?

**Mostly.** The underlying question: if one user can flip the mean's sign, the level isn't known.

- Borealis D60 to D150 have 1080 to 3025 users, but relative SE is 3 to 7.5, because one user (4811) sits at −27,657.
- Cobalt D120 and D150 likewise (users 6402 and 12685).

This doesn't remove anyone. It only says those cells can't anchor a curve, which fits the brief's "don't remove without justification". "Clear sign" means |mean| > 2·SE, the conventional 95% bound, so nothing is tuned.

One weakness: with heavy tails, the SE is itself unstable. A bootstrap would be sounder, but it should give about the same answer for these cells.

### D. Borrowing another market's level: is it ever safe?

**This is a new check, and it's the strongest piece.** Where the same segment is observed with ≥ 500 FTDs in both A and B, compare B's level to A's:

| segment | B/A level, median (min–max) |
|---|---|
| aurora | **3.48** (2.45–6.44) |
| dune | **1.52** (1.06–2.46) |
| iris | 1.25 (0.43–2.04) |
| ember | **0.87** (−0.12 to 1.36) |

**In most segments, the same segment's level differs a lot between markets.** So borrowing a level is not defensible by default. It needs proof for that specific segment:

- **ember:** A and B agree (A/B mask 0.14), and C's thin data doesn't contradict them → borrowing is defensible.
- **fjord:** only B has it, so there's nothing to show agreement, and C contradicts B at D90 (C 5.9 vs B 41.7 on 94 users, z = −3.7) → blank.
- **harbor:** only B is usable (A never reaches 500 FTDs), and C is negative at every horizon while B is positive → blank. Statistically harbor is weak evidence (n = 8 to 19); the real reason is "one market and nothing to confirm it".
- **grove:** no reference with ≥ 500 FTDs → blank.

## Revised suggestion

```
for each cell of the chosen curve (notebook 03, unchanged):

G1  EVIDENCE    a trusted C anchor, or an approved borrowed level?   no  -> BLANK
G2  BORROWING   allowed only if ≥ 2 markets have this segment and agree
                (A/B mask ≤ tolerance) AND C's own data doesn't contradict  -> else BLANK
G3  ANCHOR      last cell with ≥ 500 users AND |mean| > 2·SE
G4  DISTANCE    horizon / anchor:
                  ≤ 2×    publish
                  2–6×    publish + flag + error band (from the calibration table)
                  > 6×    BLANK  (expected error 0.57 — any c ≤ 0.5 agrees)
```

The difference from before: **blanks come only from checks that don't hinge on choosing c precisely.** The uncertain middle (2–6×) is published with an honest error band instead of being cut at an arbitrary point.

### What this gives today

| segment | anchor | result |
|---|---|---|
| aurora | D180 | D360 is 2×: **all published** |
| dune | D210 | 1.7×: **all published** |
| cobalt | D60 (D90 just fails, relative SE 0.51) | D180–D360 is 3–6×: **published with a flag**, none blank |
| borealis | D40 | D240 is 6×: flagged; **D270–D360 blank** |
| ember | borrowed (A and B agree) | **published**, source `reference` |
| fjord | none (one market, C contradicts) | **all blank** |
| harbor | none (one usable market, opposite sign) | **all blank** |
| grove | none | **all blank** |

## How to defend it

1. **Show the sensitivity table.** For c = 0.2, 0.25, 0.35 and 0.5, list which cells would flip between published and blank. The blanks above should not change, and the flags absorb the rest.
2. **Test the gate on the fixtures:** the error of published cells, the error of cells that would have been blanked, and coverage. A good gate shows a clear gap between them.
3. **State the known limits.** The calibration uses A/B curves that production already smoothed, so real errors on C are likely higher and the bands optimistic. Four of the calibration segments (fjord, harbor, iris, juniper) have curves in only one of A or B.

Two choices are yours. First, whether "clear sign" (G3) is acceptable, since it overrides production's 500 rule for borealis and cobalt. Second, whether the middle band should be **published with a flag** (my suggestion) or **blanked**, which is stricter and depends more on c.

### Me (2026-12-06T15:12:57)

write a local markdown file for this discussion under @docs/ lets discuss on that

### Claude (2026-12-06T15:13:48)

I wrote the discussion to `docs/publish_gate.md`. It isn't committed. I linked it to `docs/decisions.md`: it's the "separate layer" that D1 refers to, and the borrowing check reuses D2's two-market rule rather than adding a new one.

It has eight sections:

1. **Problem:** a blank can't win any test, and today's blanks happen by default rather than by a rule.
2. **Rejected approaches:** a fixed price for a blank (no defensible way to set it), and pricing a blank at Baseline's error (every blank turns back into Baseline's number).
3. **Evidence:**
   - error rises with distance, and segments differ a lot;
   - a trusted point needs a clear sign as well as 500 users;
   - the same segment's level usually differs between A and B;
   - whether C's own data contradicts the reference.
4. **Proposed gate:** four checks. Cells 2–6× from the last trusted point are published with a flag; cells beyond 6× are blanked.
5. **Today's result:** worked out by hand, not yet run as code.
6. **How to test the gate.**
7. **Known weaknesses.**
8. **Open questions:** five, listed below.

Two things are new or differ from what I said in chat:

- **Contradiction bar:** the doc sets it at |z| > 3, not 2, to allow for testing about 10 horizons. Fjord's D90 (z = −3.7) still fails it.
- **Borealis and cobalt:** since D7 their chosen curve is Baseline. Their results in §5 don't change, because the gate's anchor and distance checks don't depend on which strategy produced the curve.

The numbers come from scripts in `/private/tmp/claude-501/s/217091681897/scratchpad/`, which can be cleared. If the doc becomes a spec, those checks should move into the notebook or tests.

Where would you like to start? These are the open questions that change results:

1. Should a trusted point need a clear sign as well as 500 users? That alone decides whether borealis D270–D360 is blank.
2. Should cells 2–6× from the last trusted point be published with a flag, or blanked?
3. Should the distance check use the pooled error curve (all segments together), or each segment's own curve?

### Me (2026-12-06T15:20:01)

anything we have to care ? since we didnt read @docs/decisions.md well

### Claude (2026-12-06T15:20:29)

I did read D1–D8 earlier, but only skimmed them, so I'll check the points where they might conflict with the gate doc. I'll also recompute the calibration. I just noticed it pools iris and juniper, which aren't C segments.

### Claude (2026-12-06T15:20:44)

Yes, there are four things to care about. The recalibration turned up one real mistake in my doc.

## 1. Calibration used iris and juniper, which are not C segments (my mistake)

A/B hold 10 segments. Iris and juniper don't exist in C. I pooled them into the distance curve, and iris also appears in the B/A table.

D3 says another segment's curve has no meaning for this segment. Calibrating on C's eight segments only:

| distance | all 10 segments (mean APE) | C's 8 segments only |
|---|---|---|
| 1–2× | 0.18 | 0.20 |
| 2–3× | 0.27 | **0.31** |
| 3–4× | 0.33 | 0.39 |
| 4–6× | 0.41 | **0.50** |
| 6×+ | 0.57 | **0.73** |

The 8-segment curve is steeper, so my doc's curve was too optimistic. With the new numbers, 4–6× has a mean error of 0.50, which is near the "blank for any `c` ≤ 0.5" territory I used to justify cutting at 6×. The 6× cutoff is now less defensible, and the cut could move toward 4×. I haven't changed the doc yet.

## 2. D2 and D3 already make half of the gate's decisions

D2 (two markets and an A/B mask gain) and D3 (no cross-segment fallback) already decide fjord, harbor and grove. So:

- **G1 and G2 mostly restate D2 and D3.** The |z| > 3 contradiction test only adds something for ember, which passes it. Fjord's z = −3.7 is a supporting fact, not a gate.
- **Part of §1 is stale.** I wrote that blanks only happen "by default". Since D2, D3 and D7, they are decisions, and D7 no longer counts a blank as failing.
- **What's actually new is G3 and G4 (anchor and distance).** They affect only borealis (D270+ blank) and cobalt (flags). Aurora, dune and ember are unchanged. The doc should shrink to that, instead of presenting a four-check gate.

## 3. D5 (keep whales) sits awkwardly with the clear-sign anchor (G3)

D5 says large users are a feature of the segment. G3 says borealis and cobalt's means from D60 can't anchor a curve because of those same users. They aren't contradictory, since nobody is removed. But the gate effectively penalises whale-driven cells, so §3b needs to say this and cite D5.

## 4. D6 and D7 shift what the gate is built on

- **D6 (same-user factors):** `Points.prior_mean` exists now, but there is still no SE or standard deviation in `Points`. G3 needs one, so the gate needs another contract change. D6 re-scoring isn't done, so the chosen curves (aurora, dune, ember) may still change; the gate's anchor and distance logic doesn't depend on them.
- **D7 (borealis and cobalt = Baseline):** this helps. The calibration curve is Baseline's, and these are the two segments the gate actually acts on.

## What stays consistent

- **D1:** "when to drop is decided by a separate layer", which is this gate.
- **D4 (dune follows A):** the gate leaves dune alone.
- **D8a (ember = mean of A and B, D360 27.26):** a documented gap, because ember is borrowed and the distance check doesn't apply. A and B differ by about 15% at D360 (23.15 vs 31.38).

## Suggested edits to `docs/publish_gate.md`

1. Replace the pooled curve with the C-segments-only curve, and state why (D3).
2. Reframe §1 and §4: the gate adds only G3 and G4, and G1/G2 cite D2/D3.
3. Re-examine the 6× blank cutoff with the new numbers.
4. Add D5, D6 and D8a notes.

Should I make those edits? The cutoff in point 3 is the one that needs your call.

### Me (2026-12-06T15:26:55)

what is your suggestion on the D5 vs G3 conflict?

### Claude (2026-12-06T15:27:19)

My suggestion is to **drop G3 as written and define the anchor from the running max instead.** Nobody is removed either way, so the conflict is one of spirit rather than letter. D5 says whales are data. G3 says whale-driven cells are untrustworthy. The gate would contradict D5 if it treated them as noise.

## The anchor: the last horizon where observed data lifted the running max

The running max is already how production builds the curve. After that horizon, every published value is held or extrapolated, so that's where the curve stops resting on data. It needs no SE and no whale reasoning.

| segment | G3 anchor (clear sign) | running-max anchor | note |
|---|---|---|---|
| borealis | D40 | D30 (the 4.47 held plateau) | the notebook's caveat already says this |
| cobalt | D60 | D60 (14.08) | same |
| dune | D210 | D210 | same (the lift is user 7419, kept per D5) |
| aurora | D180 | **D120** (31.9 > D150 27.44 and D180 30.71) | stricter: D360 is 3× away, not 2× |

The anchors match G3's for three segments and are slightly stricter for aurora, so the answer is nearly the same. These come from the notebook's numbers and should be checked in code.

## Why this fits D5 better

- **The whale stays in the value and in the anchor.** The gate asks "when did the data last move the curve?" and never "is that mean trustworthy?"
- **It needs no contract change.** G3's SE would need `Points` to carry a standard deviation, on top of D6.
- **Whale sensitivity stays where D5 put it.** The notebook already reports every curve with and without the whales, so the gate can add a line to the blank reason: "anchor rests on user 4811; without him D60 is 6.0". That is a disclosure, not a filter.
- **It uses production's own convention**, which is your running-max hint. G3 added a second statistical convention.

## What we lose

A lucky high plateau counts as a solid anchor, for example a peak lifted by one whale. G3 would have caught some of that. I think that's acceptable, because the whale disclosure above covers it and D5 prefers it.

## Consequences to check

1. **Aurora moves into the flagged band** (3×), but isn't blanked.
2. **Borealis's blank may start earlier** (D210 instead of D270), depending on where the cutoff is set. That is still open (item 3 in my last message), so I'd decide the cutoff before claiming a borealis result.

If you agree, I'd rewrite G3 as the running-max anchor, remove the SE idea from the doc, and add the whale-disclosure line. Should I make that edit now?

### Me (2026-12-06T15:29:47)

i dont get it. you mean gates value to equal or above running max ? (or none)

### Claude (2026-12-06T15:29:55)

No. The gate never compares values to the running max, and it doesn't change values. The running max is only a way to **find one horizon**, the anchor. The gate then uses that horizon to measure distance.

## Step by step, with borealis

1. **Find the anchor.** Production's curve is a running max over C's observed means. Borealis's means go 4.47 at D30, then 4.30 at D50, then below 0 from D60. After D30 no observed mean ever beats 4.47, so the curve is held at 4.47. **The last horizon where data moved the curve is D30.** That's the anchor.
2. **Measure distance.** For each later horizon, compute horizon ÷ anchor. D90 is 3× the anchor, D180 is 6×, and D360 is 12×.
3. **Look up the expected error** for that distance in the calibration table. It's about 0.28 at 3–4× and above 0.5 beyond 6×.
4. **Decide.** Publish up to about 2×, publish with a flag in the middle, blank far out.

Values never come into it. Baseline's curve already satisfies "at or above the running max", because it applies one. The gate only decides whether to show each cell.

## Why use the running max for the anchor?

The anchor should be the last point the published curve actually rests on. After D30, borealis's curve is a held plateau plus a line, so every later horizon is stretched from a D30 level. That's why borealis's D360 is 12× the anchor, even though C has users observed to D240.

The other option, G3, picked the anchor as the last horizon with 500+ users **and** a clear sign. That needs a standard deviation and treats whale-driven cells as untrustworthy. The running-max anchor gives nearly the same answers without that.

## In short

| | what it does |
|---|---|
| running max | locates the anchor horizon (one number per segment) |
| distance | horizon ÷ anchor |
| gate | publish, flag, or blank, by distance |
| values | untouched |

Does that match what you had in mind, or were you asking whether blanks should be tied to where the running max flattens? Those are different ideas, and I'd like to know which one you meant.

### Me (2026-12-06T15:33:47)

so in the @docs/publish_gate.md , the ANCHOR value becomes running max (last actual horizon). right?
then explain the meaning of the distance gate

### Claude (2026-12-06T15:34:00)

Yes, with one clarification. The anchor is the **last horizon where an observed mean raised the running max**, which isn't always the last horizon with data. Borealis has C users to D240, but its anchor is D30, because no observed mean after D30 beat 4.47. So "last actual horizon" means the last horizon where data moved the curve. The doc still says G3 (clear sign), so I haven't edited it yet.

## What the distance gate means

**It answers "how far is this cell stretched from what the curve was actually built on?"**

```
distance = horizon ÷ anchor horizon
```

Everything after the anchor is held or extrapolated. The further out a cell is, the more it relies on an assumption, such as a line or a plateau, rather than on data.

The A/B mask measured how much that matters. On Baseline, over cells with a hidden truth:

| distance from anchor | typical error (mean) | in plain words |
|---|---|---|
| up to 2× | 0.18–0.20 | close to what production already accepts |
| 2–3× | 0.27–0.31 | noticeably off |
| 3–6× | 0.33–0.50 | often more than a third off |
| over 6× | 0.57–0.73 | frequently wrong by half or more |

The ranges are all 10 A/B segments vs C's 8 segments only. The C-only column is steeper, which is the one that matters.

**The gate turns that into three zones:**

| zone | action | meaning for the reader |
|---|---|---|
| near (≤ 2×) | publish | the curve rests mostly on data |
| middle (2–6×) | publish with a flag and an error band | usable, but the band is part of the answer |
| far (> 6×) | blank | the expected error is high enough that no reasonable cost of "no number" prefers a number |

**Example, borealis (anchor D30):** D60 is 2×, so publish. D90 to D180 (3–6×) is published with a band. D210 and later (over 6×) is blank.

## Two caveats

1. **The calibration uses a different anchor.** In the A/B mask, the anchor is the last known horizon. For the gate it's the last running-max lift. They differ when a curve is flat for a stretch (B's fjord is flat from D180 to D330). To be consistent, I should recompute the table with the anchor defined the same way as the gate.
2. **The 6× cutoff isn't settled.** Using the C-only curve, 4–6× has mean error 0.50 and 6×+ has 0.73, so the blank may move toward 4×. That's your decision, and the sensitivity table (`c` = 0.2 to 0.5) is how to show it.

Should I update the doc with the running-max anchor, the C-only calibration, and the recalibration in caveat 1?

### Me (2026-12-06T15:35:40)

okay update

### Claude (2026-12-06T15:35:44)

I'll first recompute the calibration with the running-max anchor, on C's eight segments, and check the anchors for today's C. Then I'll edit the doc.

### Claude (2026-12-06T15:36:50)

I updated `docs/publish_gate.md` (revision 2, still uncommitted). I recomputed the error table with the running-max anchor on C's eight segments only. The recalibration changed the borealis result.

## What changed in the doc

- **Anchor:** it is now the last horizon where an observed mean (500+ users) lifted the running max. Computed from C: aurora D120, borealis D30, cobalt D60, dune D210.
- **Error curve:** it uses only C's eight segments with that anchor. All 10 A/B segments gave a flatter curve, so the old table was too optimistic.
- **Gate:** two checks, anchor and distance. D2 and D3 already decide ember, fjord, grove and harbor, so I removed the contradiction test as a gate and kept it as supporting evidence.
- **Whales (D5):** each flag or blank reason states what the anchor rests on. It's a disclosure, not a filter.
- **New sections:** a sensitivity table for the blank cutoff and a table relating the gate to D1–D8a.

## New error curve (C's 8 segments, running-max anchor)

| distance from anchor | mean error | cells off by more than 50% |
|---|---|---|
| ≤ 2× | 0.18 | 5% |
| 2–3× | 0.30 | 15% |
| 3–4× | 0.37 | 22% |
| 4–6× | 0.47 | 32% |
| > 6× | 0.67 | **60%** |

## What it gives today

| segment | result |
|---|---|
| aurora | all published (anchor D120, D360 is 3×, flagged from D270) |
| dune | all published |
| cobalt | all published, flagged (D360 is exactly 6.0×) |
| borealis | D60–D180 flagged, **D210–D360 blank** |
| ember | published (borrowed, D2) |
| fjord, grove, harbor | blank, as now |

**Borealis changed from before.** I earlier said D270 onward, because I used the clear-sign anchor (D40). With the running-max anchor (D30), D210 is already 7× away.

Aurora and dune never change. Only borealis and cobalt depend on the cutoff, so these decide the result:

1. **Blank cutoff:** 6× (proposed) or 4×? At 4×, borealis is blank from D150 and cobalt from D270. Cobalt D360 sits exactly on the 6× line, so it's decided by a tie.
2. **Middle band (2–6×):** publish with a flag (proposed), or blank?
3. **Borealis D60–D150:** these have real C data, but the published value is the held 4.47 plateau, and the calibration doesn't cover "known but held" cells. I applied distance to them anyway and noted it as an assumption.

### Me (2026-12-06T15:37:33)

for the Questions all go with proposed.

### Claude (2026-12-06T15:37:48)

I recorded all your answers as the proposed options. Both docs are updated, and nothing is committed.

| question | decision |
|---|---|
| Blank cutoff | **6×.** Cobalt D360 (exactly 6.0×) is published. |
| Middle band (2–6×) | **Publish with a flag and an error band.** |
| Calibration curve | **One pooled curve** (Baseline, C's eight segments, running-max anchor). |
| Where it lives | **A shared module applied after `CHOSEN`,** with its own spec. |
| Borealis D60–D150 | Distance applies as for any cell; the assumption stays noted. |

- **`docs/publish_gate.md`:** the status line is now "decided, not implemented", and §9 is "Decisions" instead of open questions.
- **`docs/decisions.md`:** I added **D9** with the anchor definition, the three zones and the pooled error bands. D9 also lists the by-hand result: borealis D210–D360 blank, cobalt and aurora flagged, dune unchanged, and the reference-only segments untouched.

The gate isn't implemented yet. The next steps are:

1. Write `docs/specs/publish_gate.md`: the one shared anchor function, the zones, and the reason text.
2. Implement `src/ltv/gate.py` test-first, then rebuild the error table and the sensitivity table in code, so the by-hand numbers get checked.
3. Add the gate to notebook 03's summary.

Do you want me to start with the spec?

### Me (2026-12-06T15:41:10)

commit the change first.
and how we gonna add the gate at code level? just executable gate and use that in notebook?

### Claude (2026-12-06T15:41:40)

The docs are committed as `4854cf9` (`docs/publish_gate.md` and `docs/decisions.md`), and the working tree is clean.

## Yes, but as a wrapper strategy, not a standalone function

The gate is a `Strategy` that wraps another strategy and blanks or flags its cells:

```python
class Gated(Strategy):
    def __init__(self, inner: Strategy, bands: Bands): ...
    def estimate(self, evidence) -> Curve:
        curve = self.inner.estimate(evidence)
        anchor = running_max_anchor(evidence.target)   # one shared function
        return tuple(apply_zone(e, anchor, self.bands) for e in curve)
```

That works with the code you already have:

- **The evaluator, fixtures and `check_curve` run on it unchanged.** A blank is an `unavailable` cell, which the evaluator already handles as abstained.
- **The contract stays the same.** A blank is `value=None, source="unavailable"` with a reason. A flag keeps the value and source and adds "flag: 3.5× its anchor D60, expected error 0.37…" to the reason, so `HorizonEstimate` gets no new field.
- **Only blanks and flags are possible,** because a published cell is returned untouched.
- **The module is shared.** `src/ltv/gate.py` imports only the core, so it follows the "never another segment's file" rule.

## Pieces

| piece | what it does |
|---|---|
| `running_max_anchor(points)` | last horizon with ≥ 500 users whose mean strictly beat every earlier one; `None` if there isn't one |
| `calibrate(reference, segments)` | runs Baseline on the A/B mask and bins error by distance; returns the `Bands` table (the 3a table, in code) |
| `Gated(inner, bands)` | applies the zones: ≤ 2× untouched, 2–6× flagged, > 6× blanked, no anchor → curve unchanged (D2, D3) |

Deriving `Bands` with `calibrate()`, rather than hard-coding the numbers, keeps the table and the rule from drifting apart. The strategy still holds no state, since the bands are fixed at construction.

## In the notebook

Per the template rules, a segment section assigns only `SEG`, `WHALES`, `CANDIDATE` and `CHOSEN`. So the change goes in the helpers in section 0:

- `recommendation()` wraps `CHOSEN` in `Gated(...)` and adds columns for distance, zone and expected error. Every segment gets it without edits to its section.
- `decision()` records published, flagged and blank counts per segment.
- "Summary across segments" gets one coverage table.

## Tests

- **Integrity (unit tests):**
  - Anchor: ties don't lift, cells under 500 users are ignored, negative means, no anchor.
  - Zone edges: exactly 2× and exactly 6× are published; just over 6× is blank.
  - Published values are unchanged, unavailable cells stay unavailable, the output passes `check_curve`, and applying the gate twice gives the same result.
- **Good-logic check, in the notebook:** compare the error of the cells the gate publishes with the error on the cells it blanks, using the inner strategy's scores. That needs no new evaluator.

One caution: the gate is calibrated on the A/B mask, and it would be scored there too, which flatters it. For the separation check, calibrate leaving the scored segment out (leave-one-segment-out).

## Order, following the repo's red/green style

1. `docs/specs/publish_gate.md`.
2. Failing tests for the anchor and zones, then `gate.py`.
3. `calibrate()` with a test that reproduces table 3a.
4. The notebook helpers and the summary table.

Should I start with the spec?

### Me (2026-12-06T15:43:33)

write the spec. but for the codework, we will just add commits on this branch. so dont add the PR plan.
and after this code change, i will make another notebook that shows data and visualization of applying gate to the strategies and get the final result. so keep this in mind for making the spec

### Claude (2026-12-06T15:44:41)

The spec is written and committed as `077f369` on this branch, with no PR plan. The path is `docs/specs/publish_gate.md`.

## What the spec fixes

- **One wrapper strategy.** `Gated(inner, bands, rule)` runs the inner strategy and returns every cell as it came, flagged, or blank. It never changes a value.
- **The anchor** is the last horizon where a mean with at least 500 users strictly beat every earlier one. Ties don't lift. With no anchor, the curve is returned unchanged.
- **Zones:**
  - Up to 2× is published, and exactly 2.0 is published.
  - Above 2× up to 6× is flagged, and exactly 6.0 is flagged.
  - Above 6× is blank.
- **`calibrate(reference, segments)`** builds the error bands from Baseline on the A/B mask. It must reproduce the 3a table to two decimals, and it raises an error if a distance bin has no cells. Passing a list without one segment gives leave-one-segment-out bands, so a segment isn't scored on bands built from its own errors.
- **Reason text** is fixed for flags and blanks, so tests can check it.
- **Out of scope:** changing values, filling blanks from another source, and per-segment bands.

## Built for your next notebook

The spec has a table listing what notebook 04 needs and which function provides it. The pieces for showing the working:

- **`explain()`** gives one row per horizon: value before the gate, anchor, distance, zone, expected error, and the final value and reason. Even a blank cell keeps its pre-gate value, so you can plot what was withheld. `Gated` builds its curve from this same table, so the two can't disagree.
- **`calibrate().table`** is the error table (3a), ready to plot.
- **`score_zones()`** adds anchor, distance and zone to an evaluation, to compare error on published, flagged and blanked cells.
- **`coverage()`** gives the share of cells that got a value.
- **The cutoff sensitivity** (4×, 6×, 8×) comes from changing `Rule(blank_above=...)`, with `calibrate(edges=...)` kept matching.

## Differences from what we discussed

1. **Whale with/without numbers move to notebook 04.** The gate sees no users (D5, D6), so its reasons name the anchor horizon and its user count. I changed that line in `docs/publish_gate.md` §4 to match.
2. **Notebook 03 stays unchanged.** Earlier I planned to add the gate to its helpers; now notebook 04 does that.
3. **A gated curve with a blank gets no median WAPE**, because any abstained cell makes the curve NaN. The gate is judged by separation (error on published vs blanked cells) and coverage instead. The spec says so.

Should I start the implementation commits (failing tests first, then `src/ltv/gate.py`)?
