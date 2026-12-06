## Session 33: 2026-12-06T16:23 UTC (6e21fe18)

### Me (2026-12-06T16:23:52)

deeply read @data/ASSIGNMENT_BRIEF.md @data/ @notebooks/ @README.md 
based on the final results on the @notebooks/04_publish_gate.ipynb , im gonna make one notebook that corresponds to the "reproducible notebook" mentioned in the assignment brief.

investigate if there is things not done, so we need to do before making it

### Claude (2026-12-06T16:23:55)

I'll survey the repo state first: docs, src, tests, notebooks, and the AI log.

### Claude (2026-12-06T16:23:58)

No `ai_logs/` directory exists yet. Reading the decision record and gate docs next.

### Claude (2026-12-06T16:24:02)

Key flag so far: D6 says "segment re-scoring not done yet." Now the notebooks themselves.

### Claude (2026-12-06T16:24:14)

Notebook 04 itself flags D6 re-scoring as open. Next: run tests, check notebooks 01–03 for open questions, and confirm the notebooks still execute.

### Claude (2026-12-06T16:24:26)

Tests all pass (216) and no notebook has errors. Now checking reproducibility: does re-executing nb04 regenerate the committed CSV exactly? Also reading nb03's summary.

### Claude (2026-12-06T16:24:59)

I found four gaps to close before the final notebook, plus two smaller cleanups. Everything that exists checks out: all 216 tests pass, notebooks 01–04 have no errors, and re-running notebook 04 rebuilds `outputs/market_c_curves.csv` byte-for-byte.

## Not done

**1. The D6 re-score is still open.** It's the only analysis item left.
- `docs/decisions.md` D6 says: "segment re-scoring not done yet."
- Notebook 04's own risks section says a re-score "could change `CHOSEN` for borealis, cobalt or aurora's tail."
- So the published numbers for those three segments could still change, and the final notebook should only be built once they're settled.
- You can either do the re-score now, or close D6 as "not re-scored" and state that as a limitation.

**2. Aurora's published curve jumps unexplained at D210.** The values are 31.90, 31.90, 31.90 at D120–D180, then 44.13 at D210 (+38% in 30 days after 60 days of no growth).
- The cause is Baseline's line, which is fitted on all points, climbing past the held plateau. Aurora's curve currently equals Baseline's (nb03 summary: "today's curve equals Baseline's").
- Neither notebook explains this jump. A reviewer will see it immediately in the final table.
- It needs at least a sentence of explanation, or a decision. It ties into item 1 (aurora's tail) and D1.

**3. There's no written summary.** The brief requires one (approach by segment, risks, assumptions). The README only says it will be "built from the segment assignment table." The material exists in nb03's summary, nb04 §3–4 and `decisions.md`, but no document has been written yet.

**4. There's no AI prompt record.** The README points to `ai_logs/`, but that directory doesn't exist. This is a required deliverable.

## Cleanups

- **Notebook 03's status line is out of date.** It says "D6 is decided but not implemented yet," but it's now implemented (`Points.prior_mean`).
- **The README and `data/README.md` both say the parquet files are "not in git."** They have been tracked since commit `f00d329`.

## Brief coverage

What the final notebook can draw on, by brief requirement:

| Brief item | Covered in |
|---|---|
| 1. Observed VTD and FTD count per horizon, with the maturity mask | nb01 §1.2, §2.1 |
| 2. Support assessment (500 FTDs, too immature or sparse) | nb01, nb02, nb03 §1.1 |
| 3. Whether A/B curves are useful evidence | nb01 §5, nb03 §2.2, D2 |
| 4. How each value is produced | nb03 decisions, nb04 §3 (source and reason per cell) |
| 5. Effect of extreme values | nb01 §3, nb03 §2.3, nb04 whale lines, D5 |
| 6. Uncertainty and limitations | nb04 §1 (bands), §4 |

## Suggested order

1. Settle D6 (re-score or close it as a limitation) and decide on aurora's D210 jump, since both can change published values.
2. Build the final notebook from nb04's results plus the needed parts of nb01–03.
3. Write the summary from that notebook's final table.
4. Assemble `ai_logs/`.
5. Fix the out-of-date notes.

Do you want to start with the D6 re-score, or close it as a stated limitation?

### Me (2026-12-06T16:28:03)

lets focus on the decisions i need to make.
for each one, use /brief-report format to let me know what is the problem and what you suggest for the decision

### Claude (2026-12-06T16:28:17)

**Decision 1: D6 re-score (aurora, borealis, cobalt)**

- **Issue:** Decision D6 says the segment re-score is "not done yet", so the published curves for aurora, borealis and cobalt could still change once the same-user growth data (already in the code) is used.
- **Solution:** I suggest a time-boxed re-score: build one shared candidate that extends each curve from its anchor using growth measured on the same users, score it on those three segments, and accept it only where it passes D7; if none passes, record the scores and close D6 as a stated limitation.
- **Next step:** Need your call: run this bounded re-score, or close D6 now as a limitation without scoring it?

**Decision 2: Aurora's jump from D180 to D210**

- **Issue:** Aurora's published curve stays at 31.90 from D120 to D180 and then jumps to 44.13 at D210, because production's straight-line fit overshoots the held plateau, and neither notebook explains this.
- **Solution:** I suggest keeping the values, since this is exactly how production built the A/B curves and the publish gate never changes a value, and adding a plain explanation to the final notebook and the summary; if the D6 candidate is accepted for aurora, this question goes away.
- **Next step:** Need your call: keep the values and explain them, or treat the jump as a new candidate change in notebook 03?

### Me (2026-12-06T16:30:01)

run the bounded re-score, keep aurora values and explain

### Claude (2026-12-06T16:30:03)

I'll start by reading the strategy contract, evidence, evaluator and an existing strategy to build the candidate on.

### Claude (2026-12-06T16:30:06)

Now the evaluator, fixtures, and the D7 acceptance helper in notebook 03.

### Claude (2026-12-06T16:30:31)

I have what I need on the contract and D7. Next, the same-user data for the three segments, to see what a candidate could actually change.

### Claude (2026-12-06T16:31:13)

9 tests pass. Now the re-score: each candidate against the segment's current choice, on the same fixtures, with D7's thresholds.

### Claude (2026-12-06T16:31:52)

The jump has a concrete cause, and A's own data supports a step of that size. Now I'll record everything. First I'm reading nb04's aurora section and the cells I'll edit.

### Claude (2026-12-06T16:32:02)

I have what I need for the aurora explanation. Next I'm finding every "pending D6" mention in nb03 and nb04 so none is left stale.

### Claude (2026-12-06T16:33:10)

Five stale "not implemented" notes remain. I'll fix them with targeted replacements, after reading the full rule-6 text in cell 1.

### Claude (2026-12-06T16:33:54)

Notebook 03 runs clean, and every number in its new prose matches the output. Next, notebook 04: I'm reading the `CHOSEN` cell and the open questions that point to D6.

### Claude (2026-12-06T16:34:23)

The notebook re-runs clean and the exported CSV is unchanged, as expected. Last, I'm updating the decision record and the spec status, then running the full test suite.

### Claude (2026-12-06T16:34:42)

The re-score is done and no segment changes, so the published curves and `outputs/market_c_curves.csv` are exactly as before. Aurora's values are kept, and the notebook now explains its jump at D210. All 225 tests pass and notebooks 03 and 04 re-run with no errors. Nothing is committed yet.

**What I tested.** One shared candidate, fixed before scoring: `SameUser` in `src/ltv/strategies/same_user.py`. It rebuilds each segment's reliable C points from growth measured on the same users at consecutive horizons, then runs the segment's current strategy on them. I judged it with D7's thresholds against the current choice rather than against Baseline. The A/B mask can't judge it, because A/B curves carry no same-user data.

| segment | C backtest (current → same-user) | D360 today → if adopted | verdict |
|---|---|---|---|
| aurora | 0.11 → 0.10 | 74.41 → 52.89 | reject |
| borealis | 1.14 → 1.14 | 7.11 → 12.26 | reject |
| cobalt | 2.86 → 2.76 | 26.43 → 20.65 | reject (misses the bar by 0.001) |
| dune | 0.19 → 0.21 | 44.99 → 40.43 | reject |

I added dune to the three segments we agreed, because it was one extra row and it closes all of notebook 03's D6 next actions. Ember, fjord, grove and harbor have no C point with ≥ 500 users, so the candidate can't change them; the notebook checks this.

**Aurora's D210 jump.** The production line is fitted on all 11 reliable points, so at D210 it is already 12.23 above the held 31.90, and the curve continues from the line. A's own observed growth would give 45.11 at D210, so the step is supported by the reference market. The flat stretch from D120 to D180 comes from averaging over fewer users each horizon, held up by the running max; it isn't a pause in growth. This explanation is in notebook 04's aurora section and in its risks section.

**What changed:**
- **New:** the `SameUser` strategy and `tests/test_same_user.py`.
- **Notebook 03:** a new last section with the re-score, plus every "D6 not implemented yet" note updated.
- **Notebook 04:** status line, the comments on `CHOSEN`, aurora's explanation, four open questions, and the risks section.
- **Docs:** D6 marked as re-scored in `docs/decisions.md`, with the same status in its spec.

One decision for you:

- **Issue:** Cobalt's same-user candidate (wrapping Baseline, its current choice) misses D7's 0.10 bar by 0.001. Wrapping cobalt's earlier rejected candidate instead gives a 0.13 drop. Today's values are identical either way: D360 would go from 26.43 to 20.65.
- **Solution:** I suggest keeping the rejection. That inner strategy was picked after seeing the scores, the truth rests on 58 users, and both versions are still well above Flat (1.58) and far too high. It's reported in the notebook and in D6 as "not adopted".
- **Next step:** Need your call: keep cobalt's rejection, or accept the same-user version and lower cobalt's tail?

### Me (2026-12-06T16:36:59)

keep cobalt rejected, commit this

### Claude (2026-12-06T16:37:07)

I committed the re-score as `f83f00e` on `feat/explore-notebook`, and the working tree is clean. Nothing is pushed.

Cobalt stays rejected, so no published value changes. Notebook 03 and D6 in `docs/decisions.md` already record the near miss as "reported, not adopted", so no further edits were needed.

Three things are left before you build the final notebook:
- **Written summary:** the brief requires one, and none exists yet.
- **AI prompt record:** the `ai_logs/` folder the README points to doesn't exist yet.
- **Out-of-date note:** the README and `data/README.md` still say the parquet files are not in git, but they are tracked.
