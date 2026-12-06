---
id: final_notebook
status: implemented
owner: Wonbin Kim
decision: format agreed 2026-12-07
---

# Final notebook: one reviewer-facing entry point

## Intent

The brief asks for "a reproducible notebook containing the analysis, checks, visualisations, and reasoning". Notebooks 01–04 hold that work, but they are working notebooks (about 810 cells, 9.4 MB). `market_c_vtd.ipynb` at the repo root is the one a reviewer opens. It shows the answer first and then justifies it in the brief's step order.

It adds no new analysis. Every value it shows is recomputed from `src/`, and the final table is checked against `outputs/market_c_curves.csv` (written by notebook 04).

## Shape

```text
§0 Answer          final_wide · plot_final · check_against_csv
§1 Maturity        ftd_table · mask_effect                 brief §1
§2 Support         support_table · uncertainty_view        brief §2
§3 A/B evidence    reference_usability · plot_shapes       brief §3
§4 Method          scores_table · plot_bands               brief §4
§5 Segment cards   card(SEG) ×5 · blank_table · market_gap_table  brief §4
§6 Extreme values  whale_table                            brief §5
§7 Risks           markdown                               brief §6
A  Decision log    markdown (D1–D10, links)
```

```diff
 src/ltv/
+  chosen.py     CHOSEN (moved out of notebook 04; 04 imports it)
+  report.py     pandas only: tables for every section
+  plots.py      matplotlib: plot_final, plot_shapes, plot_bands, card
 tests/
+  test_report.py
+market_c_vtd.ipynb
```

## Rules

1. **Code cells call helpers only.** No helper is defined in the notebook. `report.py` imports no matplotlib, so `pytest` runs without the notebook group.
2. **One source for the choice.** `CHOSEN` lives in `ltv.chosen`. Notebook 04 and the final notebook both import it.
3. **Reproducibility is checked, not claimed.** `check_against_csv` recomputes the 8 × 17 table and asserts that it matches the CSV (values to 1e-9, status and source exactly).
4. **Prose.** Each reading has at most 3 bullets, with the claim in bold. Every number in the prose appears in an output of the same section.
5. **Run:** `uv run --group notebook jupyter nbconvert --to notebook --execute --inplace market_c_vtd.ipynb`.
