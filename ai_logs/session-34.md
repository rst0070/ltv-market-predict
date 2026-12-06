## Session 34: 2026-12-06T16:40 UTC (8a1c7322)

### Me (2026-12-06T16:40:56)

deeply read @data/ASSIGNMENT_BRIEF.md @data/ @notebooks/ @README.md
  based on the final results on the @notebooks/04_publish_gate.ipynb , im gonna make one notebook that corresponds to the "reproducible
  notebook" mentioned in the assignment brief.

for making the notebook, want you to investigate any open things i need to complete first (not summary, not AI logs)

### Claude (2026-12-06T16:41:13)

Still investigating: notebook 04 is read. Next I'm checking the remaining docs, tests, and whether the notebooks are fresh.

### Claude (2026-12-06T16:41:33)

Tests pass (225). Now I'm re-running the notebooks into the scratchpad to check that they reproduce the committed outputs.

### Claude (2026-12-06T16:42:22)

Everything reproduces. Last checks: numbers the docs cite that no notebook computes, and notebook 03's own open-question list.

### Claude (2026-12-06T16:42:59)

I found nothing broken. What's left is five unresolved questions, some cited numbers no code produces, and some stale docs.

**Checked first**
- **Tests:** all 225 pass.
- **Notebooks:** I re-ran 01–04 into the scratchpad. 02, 03 and 04 give exactly the same text output as the committed versions; 01 differs only by an object's memory address. `outputs/market_c_curves.csv` comes out byte-identical. The final curves can be reproduced.

## 1. Five open questions (resolve these before building the notebook)

Notebook 04 ends five segment readings with "Open question: … is an owner decision". None of them is recorded in `docs/decisions.md`. Copied into a final notebook as they are, they look like unfinished work.

| # | Segment | Open question | Numbers |
|---|---|---|---|
| a | aurora | The flagged D270–D360 may be too high | D360 is 74.41; without whales it is 53.87 or 28.17. The C backtest flag cells are +0.43 |
| b | borealis | The published 4.47 plateau at D60–D150 sits above C's own means, which are below 0 | The raw mean is about −3 on 1,080–3,025 users. The C backtest publish cell is +4.65 |
| c | cobalt | The flagged tail is probably far too high. D360 survives only because it sits exactly on the 6.0× line | C's D150 mean is −37.85 while the curve holds 14.08. The backtest is +4.98 (median signed) |
| d | dune | D240–D360 are published with no flag, but whales lift the D210 anchor | D360 is 44.99, and 29.19–33.51 without whales |
| e | ember | The A/B-mean curve gets no flag and no error band, so a reader sees no uncertainty. The C hints say C pays less | C backtest +0.34 on 48 users; notebook 01 says "C level well below A/B through D120" |

**My recommendation:** close all five in one decision, D10: no value changes, and each one becomes a stated limitation with its numbers. Changing values for any of them would start a new round of notebook 03 work. Ember is the one I'd still think about: a flag on reference-only curves is the only change that costs almost nothing.

## 2. Numbers cited in the docs that no code produces

`docs/publish_gate.md` cites several tables that came from scratch scripts. Those scripts are gone (the Sources section points to an old scratchpad path), and no notebook computes the tables:

- **§1:** relative SE by cell (aurora D180 0.27, borealis D150 7.55, …). This is the argument that the 500 rule counts users rather than measuring precision.
- **§3c:** the B/A level ratios (aurora 3.48, dune 1.52, ember 0.87). These back D2.
- **§3d:** the z-scores of C against the reference (fjord D90 −3.7, …).

§6 of the same doc said these checks "should move into code". If the final notebook uses any of them to justify D2 or the gate, it has to compute them; otherwise it should leave them out.

## 3. Coverage gaps against the brief

- **Brief item 1 (observed VTD and FTD count at every horizon):** notebook 01 §2.1 shows the means and section 1 has the counts, but no single table puts them side by side for the 8 × 17 cells. The final notebook needs one.
- **Brief item 3 (are A/B useful?):** this evidence is spread across notebook 03's 411 cells. You'll need to choose a short subset, probably the per-segment scores of each candidate against Baseline and Flat, plus the D7 verdicts.
- **Brief item 5 (extreme values):** `whale_line` shows the effect, but the "gap" and "tail" whale groups are defined only in `ltv.whales` and notebook 03. The final notebook has to define them in words.

## 4. Stale docs and authoring scaffolding

- **`README.md`:** still shows the Baseline-vs-Flat "starting point" table. It doesn't mention the publish gate (D9) or the final results, and the Deliverables row says `notebooks/` instead of naming the one notebook.
- **`docs/publish_gate.md`:** the §5 heading still says "(by hand; to be checked in code)", though it has been checked. The Sources line names deleted scratch scripts.
- **Notebook 04:** cell [1] (the authoring template and its rules) and the line "Status: draft, complete" are scaffolding that shouldn't go into the deliverable.
- **Minor:** there are leftover `__pycache__` files for modules that were removed (`scenario/`, `reference_shape`). They're gitignored and harmless.

## 5. A structural question for you

Should the single notebook be a new `05_…` (or `analysis.ipynb`) that imports `src/`, with 01–04 kept as a working appendix? Or should it replace them? I'd keep 01–04 as the audit trail and link to them, because the final notebook can't hold notebook 03's 411 cells.

If you agree with D10 as above, I can draft its text in `docs/decisions.md`, then sketch an outline of the final notebook mapped to the brief's six analysis items.

### Me (2026-12-06T16:44:52)

focus on the open questions.
spawn one subagent per question to investigate it and to bring suggestion on that.
for each quesiton report me in /brief-report format so that i can get the situation and suggested solution for each

### Claude (2026-12-06T16:45:37)

I've started five read-only investigations, one each for aurora, borealis, cobalt, dune and ember. When they're all done I'll send you one three-bullet brief per question.

### Claude (2026-12-06T16:46:20)

Dune's report is back (1 of 5); still waiting on aurora, borealis, cobalt and ember.

**dune**
- **Issue:** D240–D360 are published with no flag, but one user (7419) accounts for 80% of the D180→D210 jump in the D210 anchor, so D360 falls from 44.99 to 29.19–33.51 without whales.
- **Solution:** Keep the values and state the whale range (D360 29.19–44.99) as a limitation, because that user lifts the observed D210 cell itself just as much (0.745× at both D210 and D360), so flagging only D240–D360 would be inconsistent and would need a change to D9.
- **Next step:** Need your call: close dune's open question as a stated limitation with no value change.

### Claude (2026-12-06T16:46:23)

Ember's report is back (2 of 5); still waiting on aurora, borealis and cobalt.

**ember**
- **Issue:** Every ember cell is the mean of A and B and is published with no flag or error band, while the thin C backtest (48 users) has it too high (+0.34); notebook 01 overstates this as "C well below A/B", because no C horizon differs significantly from the reference (|z| ≤ 2.21).
- **Solution:** Keep the values and state the limitation, because the C/reference ratio's 95% interval (about −0.5 to 1.4) includes 1, and a band built from the A–B range (7% or less from D60 to D300) would understate the risk.
- **Next step:** Need your call: close ember as a stated limitation that names the 48-user backtest risk and a re-score once C passes 500 users, and also correct the wording in notebook 01.

### Claude (2026-12-06T16:46:26)

Borealis is back (3 of 5); still waiting on aurora and cobalt.

**borealis**
- **Issue:** Borealis shows a held 4.47 at D60–D150 while C's own mean is about −3, but that negative comes from one real loss (user 4811, −27,657 at D60); also, the "+4.65" was a relative error (11.39 against −3.12) in one backtest cell, not an absolute gap.
- **Solution:** Keep 4.47 and disclose the range with and without that user (−3.12 to 6.02 at D60, −3.73 to 22.35 at D150), because 4.47 is the production value, lies inside that range, is close to the median (about 4.6) and is below A's growth.
- **Next step:** Need your call: close borealis as a stated limitation with the whale range disclosed and no value change.

### Claude (2026-12-06T16:46:30)

Cobalt is back (4 of 5); still waiting on aurora.

**cobalt**
- **Issue:** Cobalt's D150–D360 tail rises on Baseline's line from 14.08 to 26.43 with no observed data past D60 in any market, and the thin C backtest has it far too high (median +4.98); D360 is exactly 6.0× its anchor, a real tie on whole numbers, not rounding.
- **Solution:** Keep the tail and state the limitation with the D360 range (14.08 flat, 20.65 same-user, 22.80–38.23 without whales, 26.43 chosen), because blanking D360 would only make a reader hold D330's 24.96 and goes against D9, and holding 14.08 flat fails D7 (the A/B mask figure rises from 0.06 to 0.31).
- **Next step:** Need your call: close cobalt as a stated limitation with that range and no value change.

### Claude (2026-12-06T16:47:13)

All five are back, and each recommends keeping the values and stating the limitation. None needs a new owner decision.

**aurora**
- **Issue:** Aurora's flagged D270–D360 tail (D360 74.41) looked too high, but its slope is in line with A/B: the line's D360/D240 ratio is 1.48 against 1.46 for other segments, and it grows more slowly than A or B did at their last observed points; the real uncertainty is the starting level, which whales set (D360 28.17–53.87 without them).
- **Solution:** Keep 74.41 as flagged and state the limitation: the slope matches A/B, the level depends on whales (28.17–53.87), and the same-user chain gives 52.89, because each alternative breaks a recorded decision (holding flat breaks D1, without whales breaks D5, the same-user chain breaks D7).
- **Next step:** Need your call: close aurora as a stated limitation with no value change.

**All five together**
- **Issue:** The open questions on aurora, borealis, cobalt, dune and ember are all still marked as owner decisions in notebook 04.
- **Solution:** Close all five in one decision, D10, in `docs/decisions.md`: no published value changes, and each segment's range becomes a stated limitation, because every investigation reached that answer within D1–D9.
- **Next step:** Need your call: if you approve D10, I'll write it and update the open-question lines in notebook 04, and also fix the overstated ember wording in notebook 01.

### Me (2026-12-06T16:48:26)

go ahead with keeping the values and stating the limitation

### Claude (2026-12-06T16:49:29)

The five open questions are closed as decision D10, with no value changed. I haven't committed anything.

- **`docs/decisions.md`:** new entry D10. It records the decision, the reason, and each segment's range:
  - **aurora:** the tail's slope is in line with A/B; whales set the level, so D360 is 28.17–53.87 without them, against 74.41 published.
  - **borealis:** the held 4.47 lies between C's mean with the large-loss user and without them (−3.12 to 6.02 at D60).
  - **cobalt:** nothing observed supports any cell past D60; the D360 range is 14.08–38.23, and D360 sitting exactly at 6× the anchor is real, not rounding.
  - **dune:** one user accounts for 80% of the D210 jump; the range is 29.19–44.99.
  - **ember:** the C/reference ratio is 0.56 (95% interval −0.50 to 1.41), too uncertain to rescale the curve to C's level.
- **Notebook 04:** the five "Open question" lines are now "Limitation (D10)" lines. Each one cites only numbers already shown in that segment's section, so the notebook's own numbers rule still holds. The status line now says "complete" instead of "draft, complete".
- **Notebook 01:** the ember finding no longer says C is "well below A/B". It now says the gaps are driven by single users and none is larger than about 2 standard errors.

I re-ran both notebooks with no errors, and only the prose changed. `outputs/market_c_curves.csv` is unchanged.

D10's own numbers came from the five investigations' temporary scripts, which can be deleted. The final notebook will need to recompute any of them it cites.

### Me (2026-12-06T16:50:03)

commit this

### Claude (2026-12-06T16:50:09)

I committed the change as `4e407d3` on `feat/explore-notebook`. It includes D10 in `docs/decisions.md` and the updated notebooks 01 and 04. Nothing else is left uncommitted, and I haven't pushed it.
