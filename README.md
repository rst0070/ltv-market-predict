# LTV curves for Market C

Recommended cumulative VTD curves (D7–D360) for Market C's eight segments. Start here:

1. [SUMMARY.md](SUMMARY.md): the one-page answer, approach by segment, risks
2. [market_c_vtd.ipynb](market_c_vtd.ipynb): the reproducible notebook, answer first, then the brief's steps
3. `ai_logs/`: the record of AI prompts

Run: `uv run pytest && uv run --group notebook jupyter nbconvert --to notebook --execute --inplace market_c_vtd.ipynb`

Hours spent: TODO

The parquet inputs in `data/` are committed, because the repo is private. Method and conventions: [docs/approach.md](docs/approach.md).
