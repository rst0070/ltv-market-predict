# Publish gate: when the answer is "no prediction"

Status: **decided, implemented** in `src/ltv/gate.py` (revision 2, 2026-12-06; decisions in §9). It is the "separate layer after this notebook" that [decisions.md](decisions.md) D1 refers to.

Revision 2 changes: the anchor is the running-max lift (not a clear-sign test); the error curve is rebuilt on C's eight segments only (D3) with that same anchor; the gate shrinks to two checks, because D2 and D3 already decide the reference-only segments.

## 1. The problem

The brief allows a value to be left unavailable "when the available evidence cannot support a defensible estimate". Two things are missing.

- **A rule for far cells of segments that do have data.** D2, D3 and D7 now decide the blanks for fjord, grove and harbor. Nothing decides how far a curve may be stretched past what it was built on (borealis, cobalt, aurora).
- **A way for a test to see a blank.** `curve_scores` gives a curve with any blank horizon NaN (`src/ltv/evaluate.py`). D7 stops counting a blank as a failure, but nothing can prefer one.

The 500-FTD rule counts users; it does not measure precision. On C, cells with 500 or more users have a relative standard error (SE / |mean|) from 0.21 to 7.55:

| cell | users | relative SE | 500 rule says |
|---|---|---|---|
| aurora D180 | 615 | 0.27 | reliable |
| ember D7 | 393 | 0.32 | not reliable, yet as precise as aurora D180 |
| cobalt D150 | 643 | 1.25 | reliable, sign unknown |
| borealis D150 | 1080 | 7.55 | reliable, sign unknown |

## 2. Approaches considered and rejected

### 2a. Give a blank a fixed cost `c`

Score a blank cell as `c × |truth|` (Chow's reject option), so that a blank wins wherever the expected error is above `c`.

- **The idea is sound**, but it needs a value for `c`, and nobody can give us one.
- **Reading `c` off the 500 rule fails.** Cells near 500 users with a clear sign have a median relative SE of 0.32 (aurora and dune only), so a typical error of about 0.25. But production also accepts cells with relative SE up to 7.55, and even aurora D120 (0.37, expected error about 0.30) would fail a 0.25 bar. The 500 rule implies no single precision.

### 2b. Price a blank at Baseline's error

- A new strategy can then never score worse than Baseline, but **a blank scores the same as Baseline's number**, so a test never prefers the blank.
- The general rule: a blank priced at any predictor's error behaves like that predictor. A blank is a real choice only when its price does not depend on a predictor.

### 2c. Clear-sign anchor (dropped in revision 2)

An anchor needing 500 users **and** |mean| > 2·SE would need `Points` to carry a standard deviation, and it treats whale-driven cells as untrustworthy, which sits badly with D5 (whales are kept as a feature of the segment). The running-max anchor (3b) gives nearly the same anchors without either problem.

### Conclusion

| layer | question | where | test |
|---|---|---|---|
| 1. which value | is the number better than Baseline's? | notebook 03, per segment, D7 rules | median WAPE vs Baseline |
| 2. publish it? | how far is it stretched from what the curve rests on? | **this gate**, one rule for all segments | does it separate good cells from bad ones, plus coverage (§6) |

The gate **only blanks or flags cells. It never changes a value.**

## 3. Evidence behind the gate

### 3a. Error grows with distance from the anchor

Baseline on every A/B mask cell. **Distance = horizon ÷ anchor**, with the anchor defined as in 3b (applied to the points the strategy was given). C's eight segments only (D3: iris and juniper exist in A/B but not in C, so they are left out).

| distance | cells | median APE | mean APE | 80th pct | share > 50% off | median signed |
|---|---|---|---|---|---|---|
| ≤ 2× | 136 | 0.14 | 0.18 | 0.28 | 5% | +0.09 |
| 2–3× | 73 | 0.24 | 0.30 | 0.45 | 15% | +0.18 |
| 3–4× | 37 | 0.31 | 0.37 | 0.55 | 22% | +0.25 |
| 4–6× | 41 | 0.40 | 0.47 | 0.59 | 32% | +0.26 |
| > 6× | 55 | 0.60 | 0.67 | 0.84 | **60%** | +0.35 |

For comparison, all 10 A/B segments give a flatter curve (mean 0.16, 0.27, 0.32, 0.39, 0.56), so including iris and juniper made the earlier version too optimistic.

- **It holds at every cutoff** (D30 to D120), not just pooled.
- **Errors are mostly overshoot** (median signed error +0.09 → +0.35).
- **Segments differ a lot.** Mean APE at > 6×: borealis 0.17, aurora 0.26, ember 0.68, harbor 0.70, dune 1.24. One pooled curve is a proxy.
- **Flat is worse at every distance** (always too low), so carrying forward is never the safe answer on A/B.
- **Only 15% of fixtures** have an anchor different from their last known horizon, so moving from "last known" to "running-max lift" changed little.

### 3b. The anchor: the last horizon where observed data lifted the running max

Production builds each curve as a running max over observed means with ≥ 500 users. The anchor is **the last horizon where an observed mean beat every earlier one**. After it, every value is held or extrapolated, so it is the last point the curve rests on data. It needs no SE and does not treat any user as noise (D5).

| segment | last ≥ 500 horizon | anchor (running-max lift) | D360 ÷ anchor |
|---|---|---|---|
| aurora | D180 | **D120** (31.9 > D150 27.4 and D180 30.7) | 3.0× |
| borealis | D150 | **D30** (the held 4.47) | 12× |
| cobalt | D150 | **D60** (the held 14.08) | 6.0× |
| dune | D210 | D210 | 1.7× |
| ember, fjord, grove, harbor | none | none | see D2, D3 |

Computed from C's user-level data with `ltv.evidence.cohort_points`.

### 3c. Another market's level usually differs (backs D2)

Same segment, both A and B observed with ≥ 500 FTDs, ratio B/A:

| segment | median | min–max |
|---|---|---|
| aurora | 3.48 | 2.45–6.44 |
| dune | 1.52 | 1.06–2.46 |
| ember | 0.87 | −0.12–1.36 |

So borrowing a level needs proof for that segment, which is what D2 requires (two markets and an A/B mask gain). (Iris is left out: not a C segment.)

### 3d. Does C's thin data contradict the reference? (supporting facts only)

z = (C open mean − reference level) / SE:

- **ember:** |z| ≤ 2 from D14 to D150. D7 (z = 2.21) is 1 of 10 horizons, about chance. Consistent with D2's decision to keep it.
- **fjord:** D90 z = −3.7 (C 5.9 on 94 users vs B 41.7).
- **harbor:** z = −2.0 to −2.7 from D150, on 5 to 11 users, so weak evidence.

Fjord and harbor are already blank by D2 (one market only). These numbers support D2; they are not a separate gate.

## 4. Proposed gate

```
for each cell of the chosen curve (notebook 03 + decisions.md):

A1  ANCHOR    last horizon where an observed mean (>= 500 users) lifted the running max.
              No anchor: the curve is a borrowed reference (D2) or unavailable (D2, D3).
              The gate does nothing more there.
A2  DISTANCE  horizon / anchor:
                 <= 2×    publish
                 2–6×     publish + flag + error band from table 3a
                 > 6×     BLANK
```

- **Why 6× for the blank.** Past 6×, the mean error is 0.67 and 60% of cells are off by more than half, so any cost of "no number" up to 0.5 agrees on blanking. Between 2× and 6× the choice depends on that cost, which nobody can give us (2a), so cells there are published with an error band.
- **Blank reasons name the check and its numbers.** For example: "D210 is 7× its anchor D30; expected error 0.67, 60% of such cells are off by more than half. Reader convention: hold the last published value."
- **Whale disclosure (D5).** The gate's reason names the anchor and its user count. The with/without-whale figures notebook 03 already has (for example, borealis D60 open mean is −3.1 with user_04812 and 6.0 without) are added next to it in the notebook that applies the gate, because the gate sees no users. It is a disclosure, not a filter.

## 5. What it gives today (by hand; corrected by the code, see §9)

| segment | anchor | distance of cells after it | result |
|---|---|---|---|
| aurora | D120 | D240 2×, D270–D360 2.3–3× | all published; D270–D360 flagged |
| dune | D210 | D240–D360 1.1–1.7× | all published |
| cobalt | D60 | D150 2.5×, D180 3×, …, D360 6.0× | all published; D150–D360 flagged (D360 sits exactly on the 6× line) |
| borealis | D30 | D60 2×, D90 3×, … D180 6×, D210 7× | D60 published (exactly 2×); D90–D180 published and flagged; **D210–D360 blank** |
| ember | none (borrowed, D2) | | published, source `reference` |
| fjord, grove, harbor | none (D2, D3) | | all blank, as now |

Borealis D60–D150 are known, but the published value is the held plateau (4.47), because their raw means are below it. The calibration in 3a covers cells beyond the last known horizon, not "known but held" cells, so applying distance there is an assumption.

### Sensitivity to the blank cutoff

| blank beyond | borealis | cobalt | aurora | dune |
|---|---|---|---|---|
| 4× | D150–D360 | D270–D360 | none | none |
| **6× (proposed)** | D210–D360 | none (D360 at 6.0×) | none | none |
| 8× | D270–D360 | none | none | none |

Aurora and dune never change. Only borealis and cobalt depend on the cutoff.

## 6. How the gate is tested

1. **One anchor function.** The gate and the calibration table call the same function, so the table cannot drift from the rule.
2. **Separation on fixtures:** the error of cells the gate would publish vs the error on cells it would blank. A good gate shows a clear gap (risk vs coverage, as in selective prediction).
3. **Coverage:** the share of cells with a value, reported next to every figure.
4. **Sensitivity:** the table above, rebuilt in code for each cutoff.

## 7. Known weaknesses

- **The calibration curve comes from A/B curves production already smoothed**, so real errors on C are likely higher and the bands optimistic.
- **It is Baseline's curve.** The chosen strategies differ (Aurora, Dune, Ember), and there are too few A/B cells per segment (at most 10 curves) to calibrate each one. D6 re-scoring may change them; the anchor and distance rules do not depend on which strategy produced the curve.
- **One pooled curve hides spread between segments** (3a: borealis 0.17 to dune 1.24 beyond 6×).
- **A lucky high plateau counts as a good anchor,** for example one lifted by a single whale. The disclosure line (§4) is the only protection.
- **Ratio, not days.** Distance is measured as a ratio because the horizons are roughly geometric. It was not tested against absolute days.
- **Cobalt D360 is exactly 6.0×,** so the 6× cutoff decides it by a tie.

## 8. Relation to the owner decisions

| decision | relation |
|---|---|
| D1 keep Baseline's line past the reference | values unchanged; the gate only blanks or flags them |
| D2 two markets for reference-only curves | decides ember, fjord, harbor; the gate leaves them alone |
| D3 no cross-segment fallback | also why the error curve is built on C's eight segments only |
| D5 whales kept | the anchor is a running-max lift, not a trust test; whale effect is disclosed |
| D6 same-user factors | `Points` gains no SE; chosen curves may change after re-scoring, the gate still applies |
| D7 acceptance rule | borealis and cobalt = Baseline, which is exactly what the error curve measures |
| D8a ember = mean of A and B | the distance check does not apply to a borrowed curve; its A/B split after D270 stays a documented gap |

## 9. Decisions (2026-12-06, owner: all proposed options)

Recorded as D9 in [decisions.md](decisions.md).

1. **Blank cutoff: 6×.** Cells more than 6× their anchor are blank. Cobalt D360 (exactly 6.0×) is published.
2. **Middle band (2–6×): publish with a flag and an error band** from table 3a.
3. **Calibration: one pooled curve** (C's eight segments, Baseline, running-max anchor).
4. **Where it lives:** a shared module (for example `src/ltv/gate.py`) applied after `CHOSEN`, with its own spec under `docs/specs/`.
5. **Borealis D60–D150** (known, but held at the plateau): distance applies as for any cell; the assumption in §5 stays noted.

Done: the spec ([specs/publish_gate.md](specs/publish_gate.md)) and the gate (`src/ltv/gate.py`, one shared anchor function, table 3a rebuilt by `calibrate` and checked in `tests/test_gate.py`). The §5 table was corrected by the code: borealis D60 (exactly 2×) is published, and cobalt D150 (2.5×) is flagged. Notebook 04 (`notebooks/04_publish_gate.ipynb`) applies the gate to each segment's `CHOSEN`, rebuilds the sensitivity table, checks the bands leaving one segment out, and exports the final curves.

## Sources

- Chow's reject option and the abstain-when-risk-exceeds-cost rule: [arXiv 2508.07556](https://arxiv.org/pdf/2508.07556), [arXiv 2101.12523](https://ar5iv.labs.arxiv.org/html/2101.12523), [arXiv 2210.10703](https://arxiv.org/pdf/2210.10703v2.pdf)
- Risk–coverage evaluation: [arXiv 1901.09192](https://arxiv.org/pdf/1901.09192v3)
- Limited-fluctuation credibility: [SOA study note](https://www.soa.org/Files/Edu/2018/2018-stam-22-18.pdf), [Frees, ch. 18](https://users.ssc.wisc.edu/~ewfrees/ActuarialRegression2009/C18Cred.html)
- LTV practice (uncertainty grows with horizon; backtest on older cohorts): [Mobile Dev Memo](https://mobiledevmemo.com/much-data-needed-predict-ltv/), [GameAnalytics](https://gameanalytics.com/?p=2499), [AppsFlyer](https://www.appsflyer.com/blog/measurement-analytics/overcoming-ltv-modeling-pitfalls/)
- Numbers behind §1, 3c and 3d: re-checked on 2026-12-07 against `ltv` code (all reproduce). The original scratch scripts are gone; the final notebook recomputes what it cites. The 0.32 median in §2a was not re-checked (its cell filter is not precise enough to rebuild).
