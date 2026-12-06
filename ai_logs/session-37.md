## Session 37: 2026-12-06T17:22 UTC (12141077)

### Me (2026-12-06T17:22:59)

deeply read @data/ASSIGNMENT_BRIEF.md @data/ @notebooks/ @README.md
  based on the final results on the @notebooks/04_publish_gate.ipynb , im gonna make one notebook that corresponds to the "reproducible
  notebook" mentioned in the assignment brief.

lets discuss about the format for it.
deeply investigate about it. i wanna use /show-me style for it , not verbose.

### Claude (2026-12-06T17:23:40)

The current work is spread over four notebooks: about 810 cells, 9.4 MB, and roughly 600 lines of helper code defined inside the notebooks. A reviewer needs one entry point that follows the brief's six steps and puts the answer first.

## Proposed shape

```text
notebooks/final_market_c_vtd.ipynb      ~40 cells, thin, imports src/ only
│
├── 0  Answer                 8×17 table (published · *flagged · — blank) + 1 plot
├── 1  Maturity & FTDs        brief §1   FTD heatmap, the days_observed mask demo
├── 2  Support                brief §2   500 rule → last supported horizon per segment
├── 3  A/B evidence           brief §3   C vs A vs B shape, usability (observed ≥500)
├── 4  Method                 brief §4   Baseline → two tests → acceptance (D7) → gate (D9)
├── 5  Segments               brief §4   8 cards, grouped by how each value was made
│     ├── C history + trend    aurora · borealis · cobalt · dune
│     ├── reference only       ember
│     └── blank                fjord · grove · harbor
├── 6  Extreme values         brief §5   one table: D360 / anchor with vs without whales
├── 7  Risks & limitations    brief §6
└── A  Decision log D1–D10, links to 01–04 + tests
```

How the existing material moves into it:

```mermaid
flowchart LR
    N1["01 explore"] --> S1["§1–3"]
    N2["02 baseline"] --> S4["§4 method"]
    N3["03 segments, 410 cells"] --> S5["§5 cards"]
    N4["04 gate + final"] --> S0["§0 answer"]
    N4 --> S4
    N4 --> S6["§6–7"]
    H["helpers in 03/04"] --> R["src/ltv/report.py"]
    R --> S5
```

## One segment card (the repeated unit)

```text
### aurora · C history + Baseline trend · D360 74.4 (D270–D360 flagged)

[plot: C mean (solid where n≥500, hollow below) · A · B · final curve · gate zones]

| test        | Baseline | Flat | chosen |
| C backtest  | 0.44     | 0.15 | 0.11   |
| A/B mask    | 0.21     | 0.54 | ≤ +0.05 |

- **Source:** C observed to D180, A's growth capped by the line to D240, line after that (D1)
- **Whales:** D360 drops to 53.9 / 28.2 without them, and the anchor moves to D180
- **Limitation:** the flagged tail is the level whales set, not the slope
```

All 8 cards are the same 4 cells: `card(SEG)` → plot, scores, gate, whales. The three blank segments shrink to one line each plus a reason.

## Decisions for you

| # | Question | My recommendation |
|---|---|---|
| 1 | Put the answer first, or build up to it in the brief's order? | **Answer first.** §0 is the table, and §1–7 justify it |
| 2 | What happens to notebooks 01–04? | **Keep them as working notebooks.** The final notebook links to them, and the helpers move to `src/ltv/report.py` |
| 3 | How should "owner decisions D1–D10" be framed? | **Call them the "decision log".** A reviewer reads "owner" as someone else, but these are your judgement calls, each with its reason |
| 4 | How long should the prose be? | **Readings of 3 bullets or fewer, with the claim in bold.** Notebook 04's readings run 6–12 lines; the long text goes to the summary doc |

One more point: the brief asks for the written summary as a separate deliverable. It can be generated from the same §0 table and §7 risks so the two can't drift apart. Should that be part of this step?

### Me (2026-12-06T17:29:11)

decisions:
1. answer first
2. keep them. and yes move the helpers if we gonna use them in the notebook
3. assignment brief already says about the ai usage. and my way of using ai is like pull based decision making - so let ai to explore the issue with suggestion and i make on that. so its fine
4. go with the recommendation

### Claude (2026-12-06T17:30:11)

Next comes the cell-by-cell shape and the helper API. Following the repo's convention, I'll write this into `docs/specs/final_notebook.md` once you agree, and build after that.

## Cell map (about 40 cells, every code cell is one helper call)

```text
§0 Answer
   md    3 bullets: what is recommended, how, where it is blank and why
   code  setup: load cohort + reference, CHOSEN from src
   code  final_wide()             8×17 · "*" flagged · "—" blank
   code  plot_final()             8 small panels
   code  check_against_csv()      recomputed == outputs/market_c_curves.csv
§1 Maturity & FTDs                brief §1
   code  ftd_table()              8×17 eligible FTDs, cells under 500 greyed
   code  mask_effect()            naive mean vs masked mean (the trap)
§2 Support                        brief §2
   code  support_table()          per segment: n ≥500 horizons, last supported Dn, route
§3 A/B evidence                   brief §3
   code  reference_usability()    segment × market: observed ≥500 through Dn
   code  plot_shapes()            C vs A vs B, one panel per segment
§4 Method                         brief §4
   md    flow: Baseline → candidate → two tests → D7 accept → D9 gate
   code  scores_table()           Baseline · Flat · chosen, per test
   code  plot_bands()             error vs distance from the anchor → 2× / 6×
§5 Segment cards                  brief §4
   ×5    md title line · card(SEG) → plot + scores + gate + whales
   ×1    blank_table()            fjord · grove · harbor with their reasons
§6 Extreme values                 brief §5
   code  whale_table()            anchor and D360: all users / no gap / no tail
§7 Risks                          brief §6   md only
A  Decision log                   md: D1–D10, one line each, plus links to 01–04 and the tests
```

## Where the code goes

```diff
 src/ltv/
+  chosen.py     CHOSEN: one strategy per segment (moved out of notebook 04)
+  report.py     pandas only: final_long/wide, ftd_table, support_table,
+                reference_usability, scores_table, whale_table, check_against_csv
+  plots.py      matplotlib: plot_final, plot_shapes, plot_bands, card
 tests/
+  test_report.py   tables only (core stays free of matplotlib)
 notebooks/
+  00_market_c_vtd.ipynb
```

`report.py` stays pandas-only because matplotlib is only in the `notebook` dependency group. That way `pytest` keeps running without it.

## Open points

| # | Question | Recommendation |
|---|---|---|
| 1 | Should `CHOSEN` move to `src/ltv/chosen.py`, with notebook 04 importing it? | **Yes.** It's one source, so 04 and the final notebook can't drift apart |
| 2 | Which notebook writes the CSV? | **04 stays the producer.** The final notebook recomputes the curves and asserts they equal the CSV, which makes the reproducibility visible |
| 3 | What should the file be called? | **`notebooks/00_market_c_vtd.ipynb`**, so it sorts first and reads as the entry point |
| 4 | When should the written summary be done? | **After the notebook**, built from §0 + §7 |

Once you agree on these, I'll write the spec and build it.

### Me (2026-12-06T17:31:54)

for no.3, i wanna put the notebook at the repo root. so `market_c_vtd.ipynb`
for others, agree with the recommendation

### Claude (2026-12-06T17:31:59)

Writing the spec first, per the repo convention.

### Claude (2026-12-06T17:32:53)

Spec written. Now the code: moving `CHOSEN` into src first, then `report.py`.

### Claude (2026-12-06T17:34:20)

Now `plots.py`, built from notebooks 01 and 04's plotting code, with one palette.

### Claude (2026-12-06T17:35:17)

Next, the notebook itself. I'll generate it from a script so the cell list stays easy to review, then execute it.

### Claude (2026-12-06T17:36:06)

Ran in 6 s. Now checking every output against the prose, and the plots.

### Claude (2026-12-06T17:36:59)

Now the tests for `report.py`. After that I'll run the whole suite and re-execute notebook 04 with its new `CHOSEN` import.

### Claude (2026-12-06T17:37:27)

Notebook 04's text outputs are identical after re-running, and the CSV is byte-identical to HEAD. Last step: point the README's deliverables row at the new notebook.

### Claude (2026-12-06T17:37:40)

I've built `market_c_vtd.ipynb` at the repo root, and it runs top to bottom with no errors in about 6 seconds. Nothing is committed yet. The work is on `feat/explore-notebook`.

```text
market_c_vtd.ipynb    46 cells · each code cell is one helper call
§0 Answer     8×17 table · 8 small curve plots · check_against_csv() → matches CSV: True
§1 Maturity   FTD heatmap (≥500 outlined) · mask_effect (ember D90: 3.82 unmasked vs −1.94 matured)
§2 Support    which segments can use C history, and how far
§3 A/B        how far each market is observed with ≥500 FTDs · shape plots
§4 Method     the logic flow · WAPE for Baseline, Flat and chosen · error bands → 2× / 6× cutoffs
§5 Cards      aurora · borealis · cobalt · dune · ember, then one table for fjord/grove/harbor
§6 Whales     each segment re-run without its whale groups: anchor, D180, D360
§7 Risks      level · tail · coverage
Appendix      D1–D10 one line each · links to 01–04
```

```diff
 src/ltv/
+  chosen.py     CHOSEN + ROUTE, moved from notebook 04 (04 now imports it)
+  report.py     all the tables, pandas only
+  plots.py      matplotlib plots, adapted from 01/04
   data.py       + load_unmasked(), used only for the §1 mask demo
 tests/
+  test_report.py   11 tests
+docs/specs/final_notebook.md
 README.md        deliverables row now points to the new notebook
```

**Checks:**
- All 236 tests pass.
- Notebook 04, re-run with the imported `CHOSEN`, gives identical text output, and `outputs/market_c_curves.csv` is byte-identical to the committed one.
- I read every number in the prose against the outputs. Two claims were wrong and are fixed:
  - Ember's two markets do not "agree closely" at D360 (A 23.15, B 31.38).
  - Whales don't move every D360 by "a third or more": the range is 14–62%.

**Things to look at:**
- **Cell references in the prose.** Two bullets cite results that live only in the working notebooks: the candidates' small C-backtest gains (notebook 03) and the bands understating C error (notebook 04 §1.2). The spec says every number should appear in the same section's output. I left those as references rather than adding more tables; that's your call.
- **The flagged cells' expected errors.** They come from Baseline's error on A/B, so on C they are optimistic. §7 says so, but it's the weakest number the notebook shows.

Next is the written summary built from §0 and §7. Should I commit this first?

### Me (2026-12-06T17:45:48)

at the top of the notebook, add index of it

### Claude (2026-12-06T17:45:56)

I'll put an explicit `<a id>` anchor on each heading so the links work in Jupyter, VS Code and GitHub alike. Auto-generated heading ids differ between those renderers.

### Claude (2026-12-06T17:46:15)

I added a clickable index at the top of the notebook, inside the title cell, and re-ran the notebook without errors.

```text
# Market C VTD curves, D7–D360
  intro bullets
  ## Index
  | § | Section                  | Brief step | Answers                          |
  | 0 | Answer                   |            | the 8×17 values + CSV check      |
  | 1 | Maturity and FTD counts  | 1          | …                                |
  | … |                          |            |                                  |
  | 5 | Segment by segment       | 4          | aurora · borealis · … (each one links to its card) |
  | A | Decision log             |            | D1–D10, notebooks 01–04          |
```

- **Links:** each entry jumps to its section. I put a fixed anchor (`<a id="s0"></a>` etc.) above every heading, because Jupyter, VS Code and GitHub each build their own heading links differently, so plain heading links can break in one of them.
- **Brief step column:** shows which part of the assignment brief each section answers. Step 4 covers two sections, Method and Segment by segment.

### Me (2026-12-06T18:03:54)

now commit

### Claude (2026-12-06T18:04:03)

I committed the work as `dbfa5be` on `feat/explore-notebook`; I haven't pushed it. Nothing is left uncommitted.

The commit holds nine files:
- **New notebook:** `market_c_vtd.ipynb`, with the index at the top.
- **New code:** `src/ltv/chosen.py`, `report.py` and `plots.py`, plus a small change to `data.py`.
- **Tests and spec:** `tests/test_report.py` and `docs/specs/final_notebook.md`.
- **Updated files:**
  - `README.md` now points to the new notebook.
  - `notebooks/04_publish_gate.ipynb` now takes the per-segment strategy choices from `chosen.py`. I re-ran it after that change and its results came out the same.

Still to do: the written summary, built from the answer table (§0) and the risks section (§7).

### Me (2026-12-06T18:04:26)

suggest structure of the summary too

### Claude (2026-12-06T18:04:46)

Here's a proposed structure for the summary. The brief asks for two things in it: the recommended approach for each segment, and the most important risks and assumptions. The working notebooks are for the analysis; the summary is for someone who needs the numbers and the caveats, so it should fit on one page.

## Proposed shape: `SUMMARY.md` at the repo root, about one page

```text
SUMMARY.md
1  Recommendation          3 lines: 79/136 cells valued, 16 flagged, 3 segments blank, and why
2  Headline table          segment · route · D90 · D180 · D360 · D360 range · confidence
3  Approach by segment     one line per segment, in three groups
4  How values were checked 4 bullets: maturity mask · 500 rule · two tests + D7 · publish gate D9
5  Risks and assumptions   top 5, ranked by how much they move a number
6  What would change it    when to re-run, and what for
   Links: notebook §0–§7 · outputs/market_c_curves.csv · docs/decisions.md · ai_logs/
```

## §2 headline table (real numbers)

| segment | route | D90 | D180 | D360 | D360 range | confidence |
|---|---|---|---|---|---|---|
| aurora | C history → A growth → trend | 24.75 | 31.90 | 74.41* | 28.17–74.41 (whales) | medium |
| borealis | C history → trend | 4.47* | 5.26* | — | 41.63 without 1 user | low |
| cobalt | C history → trend | 14.08 | 17.62* | 26.43* | 22.80–38.23 (whales) | low |
| dune | C history → A growth | 28.03 | 34.76 | 44.99 | 29.19–44.99 (whales) | medium |
| ember | mean of A and B | 9.08 | 17.44 | 27.26 | 23.15–31.38 (A vs B) | medium |
| fjord · grove · harbor | no value | — | — | — | | |

The D360 range column is the practical part. It tells a reader how far to trust the value they'll actually use.

## §3 approach by segment, grouped

```text
C history + borrowed growth   aurora, dune     beat Baseline on the tests (D7)
C history + production trend  borealis, cobalt Baseline kept; flagged past 2× the anchor, blank past 6×
reference only                ember            no C support; A and B agree enough (D2)
no value                      fjord, grove, harbor  < 500 users, fewer than 2 markets (D2, D3)
```

## Decisions for you

| # | Question | Recommendation |
|---|---|---|
| 1 | Format and location | **`SUMMARY.md` at the repo root**, next to the notebook |
| 2 | Headline table: full 17 horizons or key ones? | **D90 / D180 / D360 plus the range.** The full 8×17 table stays in notebook §0 and the CSV |
| 3 | How do we stop the numbers drifting from the notebook? | **Add `report.summary_table()` and a test that checks the table in `SUMMARY.md` equals it** |
| 4 | Confidence labels | **Rule-based, not a judgement call:** medium means it passed D7 or was published without a flag; low means flagged or blank cells plus truth from fewer than 100 users. I'd define the rule in code |

Once you agree, I'll write it.

### Me (2026-12-06T18:07:59)

agree. go ahead

### Claude (2026-12-06T18:08:28)

Borealis's range is misleading: its D360 is blank with all users, so both ends come from the without-whale runs. Fixing the label.

### Claude (2026-12-06T18:09:10)

I've written `SUMMARY.md` at the repo root as one page, and it isn't committed yet. All 238 tests pass, including two new ones for the summary.

```text
SUMMARY.md
1  Recommendation         79/136 cells valued, 16 flagged; fjord, grove, harbor blank
2  Headline table         D90 · D180 · D360 · D360 range · confidence   ← generated by code
3  Approach by segment    4 groups, one row each, with its test figures and decision numbers
4  How values were checked  maturity · 500 rule · two tests + D7 · gate D9
5  Risks, ranked          whales · flagged tails · thin C truth · ember A/B-only · dune A vs B
6  What would change it   when to re-run, and for which segments
```

**How the table stays in sync with the notebook:**

```text
Report.summary_table()    → the rows
Report.summary_markdown() → the exact markdown in SUMMARY.md
test: if the notebook results change, the summary test fails until SUMMARY.md is updated
```

**The confidence rule, in code:**
- **low:** the gate flagged or blanked some cells *and* the C-only test has fewer than 100 users behind it. That's borealis and cobalt.
- **medium:** every other segment with a value (aurora, dune, ember).
- **none:** every horizon blank (fjord, grove, harbor).

No segment is rated high, because none has enough C users to support a value at D360.

**Two things to know:**
- **Borealis D360 range.** Its D360 is blank with all users, so the range 23.63–41.63 comes only from the runs without its largest users. The table says "without whales only" rather than implying the blank sits inside the range.
- **The `ai_logs/` folder doesn't exist yet.** The summary's footer names it as the AI prompt record, which is the third deliverable. `tmp/collect_logs.py` looks like the start of it.

I also changed the README's deliverables row to point to `SUMMARY.md`. Should I commit?

### Me (2026-12-06T18:21:50)

commit

### Claude (2026-12-06T18:21:57)

I committed the summary as `cbe4267` on `feat/explore-notebook`; it isn't pushed. The commit adds `SUMMARY.md` along with the code that generates its headline table, the test that keeps the table in sync with the notebook, and the README link. Nothing is left uncommitted.

Of the brief's three deliverables, the notebook and the summary are done. The AI prompt record in `ai_logs/` is the one still missing.

### Me (2026-12-06T18:32:44)

commit and open PR

### Claude (2026-12-06T18:33:12)

I pushed the branch and opened the PR against `main`: https://github.com/rst0070/ltv-market-predict/pull/21. There was nothing new to commit first.

The PR is bigger than the last two commits. It has all 32 commits from this branch, which had never been pushed: notebooks 01–04, the per-segment strategies, the publish gate, the D1–D10 decisions, the final notebook and the summary.

The description has three parts:
- **Deliverables:** a table with links to each one.
- **Result:** the recommendation in one line and the pipeline.
- **Checks:** 238 tests pass, and the final notebook's values match the exported CSV exactly.

It also lists what wasn't checked:
- The flagged cells' expected error ranges probably understate the real error on Market C.
- I didn't re-run notebooks 01–03 after the last commits. They don't use the new code.

The AI prompt record (`ai_logs/`) is still missing, and the description says it will come in a later PR.
