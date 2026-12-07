# LTV curves for Market C

Recommended cumulative VTD curves (D7–D360) for Market C's eight segments. Start here:

1. [SUMMARY.md](SUMMARY.md): the one-page answer, approach by segment, risks
2. [market_c_vtd.ipynb](market_c_vtd.ipynb): the reproducible notebook, answer first, then the brief's steps
3. `ai_logs/`: the record of AI prompts

Run: `uv run pytest && uv run --group notebook jupyter nbconvert --to notebook --execute --inplace market_c_vtd.ipynb`

The parquet inputs in `data/` are committed, because the repo is private. Method and conventions: [docs/approach.md](docs/approach.md).

## Why the harness

The estimation logic is deliberately simple: production's Baseline plus three small segment changes. The effort went into checking it, and that is how AI output was validated.

- **Contract first.** Every strategy implements one interface: it takes a segment's points and the reference curves, and returns 17 values, each with its source and the reason for it ([core_contract](docs/specs/core_contract.md)). An AI-proposed method is a class behind that contract, so it can be run, not just discussed.
- **Two tests on real truth.** Any strategy can be scored on the C backtest and the A/B mask ([two_tests](docs/specs/two_tests.md)). An earlier design that scored strategies against an invented C future was dropped, because its truth was made up.
- **Integrity tests.** `tests/` pins the rules that have one correct answer: the maturity mask, the 500-FTD support rule, Baseline's constraints, the output contract, and that SUMMARY's headline table equals the recomputed one.

A method was accepted only when it passed a check I can read and run (D7 in [docs/decisions.md](docs/decisions.md)).
