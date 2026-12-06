# Owner decisions

Decisions on the questions left open by `notebooks/03_segment_by_segment.ipynb`. Each entry records the question, the decision, and what it changes. Dates are when the decision was made.

## D1. Policy past the last observed reference growth: keep Baseline's line

- **Question:** When no market has observed growth past a horizon (aurora D270–D360, borealis D300–D360, cobalt D180–D360), keep Baseline's line, carry the last value forward, or leave it unavailable?
- **Decision (2026-12-06):** Keep Baseline's line. Its reason still says that no observed reference supports it.
- **Why:** When to drop a prediction will be decided by a separate layer after this notebook, not inside each strategy.
- **Changes:** The reason text changes from "pending owner decision" to "by owner decision D1". The values do not change.

## D2. Reference-only curves: two markets and an A/B mask gain

- **Question:** For a segment with no reliable C point, may a strategy fill the curve from A/B alone?
- **Decision (2026-12-06):** Yes, but only when at least two markets have usable values (`observed` with ≥ 500 FTDs) and the curve lowers the A/B mask figure. Otherwise the curve stays unavailable.
- **Changes:** ember keeps its A/B mean curve. fjord and harbor (one market only) stay unavailable.

## D3. No fallback from other segments

- **Question:** Should a segment with no usable evidence (fjord, grove, harbor) get a curve from other segments?
- **Decision (2026-12-06):** No. They stay blank, with a reason per horizon.
- **Why:** The method assumes the segment's own data or the same segment in other markets. Another segment's curve has no meaning under that assumption.

## D4. dune follows A's shape

- **Question:** Does dune's C curve follow A (it flattens) or B (it keeps growing)?
- **Decision (2026-12-06):** Follow A's shape: `Dune` as chosen, D360 45.0. The last-4-points line, which leans on B, is not used.

## D5. Whales are kept

- **Question:** Remove the single users who set a segment's level: borealis user_04812, cobalt user_06403/user_12686, dune user_07420, fjord user_11205, grove user_06067, harbor user_15090? (IDs are `user_id`; earlier drafts cited the cohort row index, one lower.)
- **Decision (2026-12-06):** Keep all of them. Large users, including large negative ones, are treated as a feature of the segment, not an error.
- **Changes:** Rule 5 is no longer pending. The curve without whales is still reported.

## D6. Strategies may use same-user growth factors

- **Question:** Rule 6 kept strategy input to `Points`/`Evidence`, with no user-level data. Should it be opened?
- **Decision (2026-12-06):** Open it, so that strategies may use same-user step factors, which are growth measured on one fixed set of users.
- **Changes:** This changes the shared `Evidence` contract. Spec: [specs/same_user_factors.md](specs/same_user_factors.md). Every segment is then re-scored. Status: **implemented** (`Points.prior_mean`, filled by `cohort_points`) and **re-scored (2026-12-07): no segment changes.**
- **Re-score:** one shared candidate, fixed before scoring: `SameUser(inner)` (`src/ltv/strategies/same_user.py`) replaces each reliable C mean with a chain of same-user steps, `chained[b] = chained[a] + (mean[b] − prior_mean[b])`, and runs the segment's current strategy on it. It is judged by D7 against the current choice (notebook 03, last section).
- **Result (C backtest median WAPE, current → candidate):** aurora 0.11 → 0.10, borealis 1.14 → 1.14, cobalt 2.86 → 2.76, dune 0.19 → 0.21. None reaches `MIN_GAIN_C`; the A/B mask cannot move (no prior means). Ember, fjord, grove and harbor have no reliable C point, so the candidate equals the current strategy.
- **Near miss, reported not adopted:** the chain around the earlier `Cobalt` candidate gives cobalt 2.86 → 2.73, with the same values today as the pre-set candidate (D360 20.65 instead of 26.43). That inner was not the pre-set one.

## D7. Acceptance rule: a real gain is required, and a blank is not a failure

- **Question:** Rule 4 accepted noise-level gains (borealis 1.14 → 1.11, cobalt 2.86 → 2.83). It also rejected any candidate that leaves horizons blank.
- **Decision (2026-12-06):**
  - A candidate must lower the C backtest median WAPE by at least `MIN_GAIN_C = 0.10`, or lower the A/B mask median WAPE (any amount: that test rests on thick truth). It must raise neither test by more than `ACCEPT_TOL = 0.05`.
  - A candidate with no figure on a test, because it leaves horizons blank with reasons, is not counted as failing that test.
- **Changes:** borealis and cobalt candidates are rejected, so `CHOSEN = Baseline()`. Others keep their verdicts.

## D8. B's D360 step (fjord) and the A/B tail split (ember)

- **Question:** Should ember's D360 stay the midpoint of A (flat 23.15) and B (rising 31.38)? Does B's fjord jump to 147.19 at D360 on 549 FTDs count as evidence?
- **Decision (2026-12-06):**
  - **8a:** ember keeps the mean of A and B (D360 27.26). Neither test can choose a market past D270, so the mean takes no side.
  - **8b:** fjord: noted, no action. Under D2, fjord stays blank whatever B does, so the step only appears as context.

## D9. Publish gate: anchor and distance

- **Question:** When should a curve cell be left blank because it is stretched too far from the data it rests on? Spec and evidence: [publish_gate.md](publish_gate.md).
- **Decision (2026-12-06):**
  - **Anchor:** the last horizon where an observed mean (≥ 500 users) lifted the running max. Distance = horizon ÷ anchor.
  - **≤ 2×** publish; **2–6×** publish with a flag and an error band; **> 6×** blank, with the check and its numbers in the reason.
  - The error bands come from one pooled curve: Baseline on the A/B mask, C's eight segments only (D3), with the same anchor.
  - The gate only blanks or flags; it never changes a value. It lives in one shared module applied after `CHOSEN`, not in each segment's strategy (D1).
- **Why:** The 500-FTD rule counts users and does not measure precision, and no cost for a blank can be set. Distance from the anchor is measurable on the A/B mask, and it does not treat whales as noise (D5).
- **Changes (checked in code):** borealis D210–D360 become blank and D90–D180 are flagged; cobalt D150–D360 and aurora D270–D360 are flagged; dune is unchanged; ember, fjord, grove and harbor are untouched (D2, D3). Status: **implemented** (`src/ltv/gate.py`) and **applied** in `notebooks/04_publish_gate.ipynb`, which writes the final curves to `outputs/market_c_curves.csv`.

## D10. Notebook 04's open questions: keep the values, state the limitation

- **Question:** Notebook 04 left one open question each for aurora, borealis, cobalt, dune and ember: should a published value, a flag or a level change?
- **Decision (2026-12-07):** No. Every value stays as published in `outputs/market_c_curves.csv`, and each question becomes a stated limitation with its range. No gate rule changes (D9).
- **Why:** One investigation per segment found that every alternative either broke a decision already made (D1, D5, D7, D9) or rested on data too thin to support it. The numbers below come from read-only checks on 2026-12-07, re-checked the same day against `ltv` code (three corrected: aurora's A/B growth rates, borealis's "median about 4.6" removed, ember's split range); the final notebook recomputes any it cites.
  - **aurora:** the D270–D360 slope is in line with A/B. The line's D360/D240 ratio is 1.48, against a median of 1.46 for the A/B curves observed to D360 (other segments, context only, D3). Its relative growth, 0.12 per 30 days (step ÷ D240), is below A's 0.37 (D210 → D240) and B's 0.31 (D180 → D210), each over its last observed 30-day step (≥ 500 FTDs). The uncertainty is the level, which whales set: D360 is 74.41, or 28.17 to 53.87 without whales, and the same-user chain gives 52.89.
  - **borealis:** the held 4.47 at D60–D150 is production's running max. It lies inside the range with and without the gap whale (user_04812, a real loss of −27,657 at D60): −3.12 to 6.02 at D60 and −3.73 to 22.35 at D150. It is below A's growth from D30. Blanking D60–D150 while D180 is published would be incoherent. The "+4.65" in notebook 04 is an APE (11.39 estimated against −3.12), not an absolute gap.
  - **cobalt:** no market has observed cobalt past D60, so nothing observed supports any cell after it. D360 is exactly 6.0× the anchor: whole-number horizons, not rounding. Its D360 range is 14.08 (flat), 20.65 (same-user chain), 22.80 to 38.23 (without whales) and 26.43 (chosen). Holding 14.08 flat fails D7 (A/B mask 0.06 → 0.31). Blanking D360 only makes a reader hold D330 at 24.96.
  - **dune:** one user (user_07420) makes up 80% of the D180 → D210 jump (+6.26 of +7.79). The lift is already in the observed D210 cell: without the gap user the curve is 0.745× the published one at both D210 and D360. So flagging D240–D360 alone would be inconsistent. The D360 range is 29.19 to 44.99.
  - **ember:** no C horizon differs significantly from the A/B mean (|z| ≤ 2 from D14 to D150; D7 +2.21, above). The C/reference ratio is 0.56, 95% CI −0.50 to 1.41, so scaling the level to C is not supported. A band from the A–B split (7% or less from D90 to D300; 11.5% at D60) would understate the risk. The known risk is the C backtest on 48 users (median signed +0.34); re-score once C's ember passes 500 users.
- **Changes:** Notebook 04's "Open question" lines become "Limitation (D10)" lines. Notebook 01's ember finding no longer says C is "well below" A/B. No value, flag or blank changes.
