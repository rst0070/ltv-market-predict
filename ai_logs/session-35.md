## Session 35: 2026-12-06T16:51 UTC (534a38c9)

### Me (2026-12-06T16:51:25)

deeply read @data/ASSIGNMENT_BRIEF.md @data/ @notebooks/ @README.md
  based on the final results on the @notebooks/04_publish_gate.ipynb , im gonna make one notebook that corresponds to the "reproducible
  notebook" mentioned in the assignment brief.

for making the notebook, want you to investigate any open things i need to complete first (not summary, not AI logs)

### Claude (2026-12-06T16:51:27)

I'll start by reading the repo layout, the decisions doc, and the four notebooks.

### Claude (2026-12-06T16:51:32)

Now the notebooks. I'll dump notebook 04 (cells and text outputs) first, since it holds the final results.

### Claude (2026-12-06T16:51:45)

Notebook 04 read in full. Now notebooks 01–03: headings, open/pending markers, errors, and execution state.

### Claude (2026-12-06T16:52:53)

My quoting broke the search (zsh doesn't word-split variables). Re-running it properly:

### Claude (2026-12-06T16:53:22)

Several D10 and publish_gate.md numbers are not computed anywhere runnable. Last checks: any open markers left in docs and specs, and whether the exported CSV is internally consistent.

### Claude (2026-12-06T16:53:59)

The pipeline behind notebook 04 is finished and reproducible, so nothing blocks the values themselves. I found five open items to settle before you write the final notebook.

**What I checked**
- All 225 tests pass.
- I re-ran notebooks 01–04 from scratch against the current `src/` and compared them with the saved versions. The text outputs match exactly; the only difference is one memory address in 01. `outputs/market_c_curves.csv` comes out byte-identical (136 rows, 79 with a value).
- In the CSV every published curve is non-decreasing, and every blank cell has a reason.
- No unresolved "open question" is left in the docs or specs.

## Must resolve first

**1. Numbers cited in the docs that nothing in the repo computes.** D10 says "the final notebook recomputes any it cites". These figures appear in no notebook and no `src/` code:

| Where | Number not reproduced |
|---|---|
| D10 aurora | D360/D240 ratio 1.48 vs the A/B median of 1.46; relative growth 0.12 per 30 days vs A 0.14 and B 0.21 |
| D10 borealis | "median about 4.6" for the range with and without whales |
| D10 dune | 80% of the D180→D210 jump is one user (+6.26 of +7.79); the without-gap-user curve is 0.745× the published one |
| D10 ember | \|z\| ≤ 2 from D14 to D150 (D7 z = 2.21); C/reference ratio 0.56, 95% CI −0.50 to 1.41; A–B split ≤ 7% |
| publish_gate.md §1 | relative-SE table (0.21 to 7.55) |
| publish_gate.md §3c | B/A level ratios (aurora 3.48, dune 1.52, ember 0.87) |
| publish_gate.md §3d | fjord D90 z = −3.7; harbor z = −2.0 to −2.7 |

These came from scratch scripts in an old scratchpad, which `publish_gate.md` "Sources" still links and which are gone. 01's ember finding also cites D10 for the "within 2 SE" claim, which is circular. For each number, decide whether the final notebook recomputes it or stops citing it. The ember z and ratio, and the dune 80%, carry real arguments, so I'd recompute those.

**2. Most of the analysis lives in notebook cells, not in `src/`.**
- 03's scoring and decision table (`scored`, `with_candidate`, `DECISIONS`) and all of 04's helpers (`gate_table`, `plot_gated`, `zone_check`, `whale_line`, `separation`, `final_long`, and others) are notebook code.
- 04 never shows the per-segment median WAPE results (Baseline vs Flat vs chosen, on both tests). That is the evidence behind each choice, and it lives only in 03, a 6 MB notebook of 411 cells.
- So the final notebook needs these helpers either moved into `src/` (for example an `ltv/report.py`) or copied in. Moving them keeps the notebook thin, as the README promises.
- The `CHOSEN` mapping is also hard-coded in 04 and checked against 03's D360 values. In the final notebook it should be defined once.

**3. Branch state.** `feat/explore-notebook` is 29 commits ahead of `main` and has no remote branch, so notebooks 01–04, the gate and D6–D10 exist only on your machine. Push and merge before anyone else is meant to reproduce anything.

## Should fix (small)

**4. Stale statements that the final notebook would contradict:**
- `data/README.md` and the README's Deliverables section say the parquet files are not in git. They have been tracked since commit `f00d329`.
- The README doesn't mention the publish gate, D1–D10, or which notebook is the final one.
- The `publish_gate.md` §5 heading still says "by hand; to be checked in code", although §9 says the code corrected it.
- Ember wording differs between documents. 04 §4 says the C backtest "hints that C pays less", while D10 says thin C data "does not contradict the A/B mean". Pick one framing.
- 03 refers to anonymised users as "him" (users 7419 and 11204). Use "the user" or "they" if that text moves into the final notebook.

**5. Reproducibility guard (optional).** CI runs `pytest` only, and no test executes a notebook. A single nbconvert step, or a test that compares the final notebook's table with `outputs/market_c_curves.csv`, would make "reproducible" something CI checks.

## What the final notebook can drop
- 03 and 04's "How to fill a segment section" templates and authoring rules.
- 01's "Questions for the next step", which the decisions have since answered.
- 03's per-candidate detail for rejected strategies. One scores table plus the verdicts is enough.

If you want a starting point, I'd do item 2 first: moving the helpers into `src/` with tests is the largest piece, and the numbers in item 1 can then be computed from the same code.

### Me (2026-12-06T16:57:09)

i guess no.2 is not the problem? just that is work of cleaning codebase (engineering) . is no.2 for anything above it?

### Claude (2026-12-06T16:57:16)

You're right, I overstated it. Item 2 is engineering cleanup, and nothing above depends on it.

- **Item 1 doesn't need it.** Each missing number (ember z and ratio, dune's 80%, aurora's ratios and so on) is a few lines on top of `load_cohort`, `cohort_points` and `load_reference`, which are already in `src/`. They can go straight into notebook cells.
- **Copying the helpers works.** Pasting 03's and 04's helper cells into the final notebook produces the same outputs, because both notebooks reproduce exactly against the current code. Moving them into `src/` only makes the notebook shorter and tested; it changes no result.

One piece of item 2 is about content, not code: **the final notebook has to show the per-segment test scores.** Notebook 04 doesn't. The median WAPE results (Baseline vs Flat vs chosen, on the C backtest and the A/B mask) are only in 03, and they are the evidence for why each segment got its strategy, which the brief asks for. That is a content decision: which scores table goes into the final notebook. How the code is organised behind it is up to you.

So the real list before writing the notebook is:
1. Recompute or drop the numbers in item 1.
2. Decide which scores table from 03 the final notebook shows.
3. Push and merge the branch (item 3).

Items 4 and 5 are small fixes you can do at any point.

### Me (2026-12-06T16:57:53)

recompute the item 1 numbers first

### Claude (2026-12-06T16:57:55)

I'll read the data and evidence APIs first so the script uses the same code as the notebooks.

### Claude (2026-12-06T16:58:48)

Most numbers reproduce. Two don't yet (aurora's A/B growth rates and borealis's "median about 4.6"), and the dune whale shows up as `user_07420` where the docs say "7419". I'll check those three.

### Claude (2026-12-06T16:59:28)

I recomputed all the numbers using the repo's own loaders (`load_cohort`, `cohort_points`, `whale_groups`, and the chosen strategies). Most reproduce exactly, but four claims are wrong or can't be reproduced, and the whale user IDs cited throughout the docs are off by one.

## Reproduced

| Claim | Recomputed |
|---|---|
| aurora: line D360/D240 = 1.48; A/B median 1.46 | 74.41 / 50.19 = **1.483**. Median **1.464** over the 8 A/B curves observed at both D240 and D360, which include iris and juniper (context only) |
| aurora: line grows 0.12 per 30 days | 6.06 per 30 days ÷ D240 = **0.121** |
| borealis: D60 −3.12 to 6.02; D150 −3.73 to 22.35 | **exact** (all users vs without the gap user) |
| dune: one user is +6.26 of the +7.79 jump; 0.745× | D180→D210 open mean 34.76 → 42.55 = **+7.79**; that user's share **+6.26 (80%)**; without them the curve is **0.745×** at both D210 and D360 |
| ember: \|z\| ≤ 2 from D14 to D150, D7 z = 2.21 | **exact**; the largest \|z\| from D14 on is −1.97, at D90 |
| ember: C/ref ratio 0.56, 95% CI −0.50 to 1.41 | sum of C means ÷ sum of reference, D7–D150: **0.56**. The bootstrap CI is −0.49 to 1.42; it moves slightly with the random seed |
| gate §1: relative SE 0.21 to 7.55; the 4 example cells | **exact** (43 cells with ≥ 500 users; 0.27, 0.32, 1.25, 7.55) |
| gate §3c: B/A median 3.48, 1.52, 0.87 and the ranges | **exact** |
| gate §3d: fjord D90 z = −3.7; harbor −2.0 to −2.7 from D150 | **exact** (−3.71; −2.02 to −2.69 on 5 to 11 users) |
| cobalt: the whole D360 range, and flat failing D7 (0.06 → 0.31) | already computed in notebooks 02, 03 and 04 |

## Wrong or not reproduced

1. **aurora: "below A's 0.14 and B's 0.21"** does not reproduce. Measured as the relative growth over each market's last observed 30-day step, A is **0.37** (D210→D240) and B is **0.31** (D180→D210). I tried several other definitions and none gives 0.14 or 0.21. The conclusion still holds, and more strongly: the line's 0.12 is well below both. The figures need replacing.
2. **borealis: "close to the median (about 4.6)"** does not reproduce. The median across the three variants (all users, without the gap user, without the tail) is 5.71 at D60, 6.94 at D90, 8.17 at D120 and 12.03 at D150, or 6.48 pooled. The held 4.47 does lie between C's mean with the whale (below 0) and without it, so "inside the range" is true. "Close to the median" is not, especially at D150, so I'd drop that phrase.
3. **ember: "A–B split 7% or less from D60 to D300"** is wrong at D60, where half the A–B gap is 11.5% of the mean. From D90 to D300 the largest value is 7.2%, so the claim holds for **D90–D300**.
4. **Whale user IDs are row indexes, not `user_id`.** "User 4811" is `user_04812`, 7419 is `user_07420`, 6402/12685 are `user_06403`/`user_12686`, 11204 is `user_11205`, and 6066 is `user_06067`. This affects decisions.md D5 and D10, notebook 01, notebook 03 and publish_gate.md. A reviewer looking up "user 7419" in the data would find the wrong person. The final notebook should print `user_id`.

I didn't check one figure: the "median relative SE 0.32" in publish_gate.md §2a, whose cell filter ("near 500 users, clear sign") is too vague to recompute reliably. That section argues for a rejected option, so I'd drop the number rather than rebuild it.

The script is at `/private/tmp/claude-501/s/885977402969/scratchpad/recompute.py`. It lives in the scratchpad, so it can be cleared; its calculations are what should move into the final notebook.

Next steps:
- Correct items 1–3 in decisions.md D10.
- Switch the whale references to `user_id` in the docs and in 03's text.

I haven't edited any repo file yet. Do you want me to make those doc fixes?

### Me (2026-12-06T16:59:39)

yes, fix the docs

### Claude (2026-12-06T16:59:56)

I'll also fix the dead scratch-script link in publish_gate.md "Sources", since it points readers to files that no longer exist.

### Claude (2026-12-06T17:00:05)

I fixed `docs/decisions.md` and `docs/publish_gate.md`. Nothing is committed yet.

**`docs/decisions.md`**
- **D5:** the whale IDs are now real `user_id`s (user_04812, user_06403/user_12686, user_07420, user_11205, user_06067, user_15090), with a note that earlier drafts cited the row index, which is one lower.
- **D10, aurora:** A's and B's growth rates are now 0.37 (D210→D240) and 0.31 (D180→D210), with the definition stated. The line's 0.12 is still below both, so the conclusion stands.
- **D10, borealis:** I removed "close to the median (about 4.6)". The "inside the range" claim and the "below A's growth" claim both still hold.
- **D10, ember:** the split claim now reads "7% or less from D90 to D300; 11.5% at D60".
- **D10, dune and borealis:** the whale IDs are now `user_id`s.
- **D10, "Why":** it now records that the numbers were re-checked against the `ltv` code, and which three were corrected.

**`docs/publish_gate.md`**
- The whale ID in §4 is now user_04812.
- I changed the §5 heading from "to be checked in code" to "corrected by the code, see §9".
- In "Sources", I replaced the link to the deleted scratch scripts with a note: §1, 3c and 3d were re-checked and all reproduce, and the 0.32 in §2a was not re-checked.

Notebooks 01 and 03 still cite whale users by row index, both in their text and in their printed tables, and I didn't touch them. It only matters if that text moves into the final notebook. If it does, print `user_id` there.

Do you want me to commit these two doc changes?

### Me (2026-12-06T17:01:06)

yes commit

### Claude (2026-12-06T17:01:12)

I committed the two doc fixes to `feat/explore-notebook` as `d5befaf`, and the working tree is clean. The branch is still local only; it isn't pushed or merged into `main`.

Two items remain before you write the final notebook:
1. **Scores table:** decide which per-segment results table from 03 goes in. It should show median WAPE for Baseline, Flat and the chosen strategy on both tests.
2. **Push and merge:** push the branch and merge it into `main`.
