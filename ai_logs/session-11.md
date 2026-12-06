## Session 11: 2026-12-05T07:48 UTC (ef0d9f46)

### Me (2026-12-05T07:48:22)

<command-message>wonbin:merge-decision</command-message>
<command-name>/wonbin:merge-decision</command-name>
<command-args>https://github.com/rst0070/ltv-market-predict/pull/14 
follow the link to check the spec</command-args>

### Claude (2026-12-05T07:48:57)

The PR is close to ready. Tests pass (51/51) and the real data files load. I'm waiting on the independent spec audit before I write the merge card.

### Claude (2026-12-05T07:49:02)

Waiting on the audit; the mechanical checks are done.

### Claude (2026-12-05T07:49:06)

Plain `int64` ftd_count is accepted, which the PR listed as not verified, and a bool `vtd` column is rejected, both checked by hand. Still waiting for the audit to finish.

### Claude (2026-12-05T07:49:54)

# PR #14 — feat(core): core_hardening: load type checks, NA-safe guard, per-call reference copy        Spec: [#13](https://github.com/rst0070/ltv-market-predict/issues/13)

**Suggest: MERGE** · confidence MED · risk MED (`src/ltv/data.py`: the core error contract gets a new `CohortRule.SEGMENT` and new `SourceDataError` raises)
> Every AC and the regression test match the spec, and each has a named test. All 51 tests pass when run locally at `f2cfd41`. Confidence is MED because this repo has no CI that runs tests, and the author's red check was done by hand.

## Spec vs code
```mermaid
flowchart TD
    P["data/*.parquet"] --> LC["load_cohort"]
    P --> LR["load_reference"]
    LC --> TC["type check before mask, AC-1"]
    TC -- bad --> SE["SourceDataError names column + dtype"]
    TC --> CAST["cast vtd_dN to float64, AC-2"]
    CAST --> MS["missing column now SourceDataError at load"]:::added
    CAST --> CC["check_cohort"]
    LR --> TR["type check, AC-3 / AC-4 unchanged frame"]
    TR -- bad --> SE
    SF["scenario_fixture"] --> CC
    CC --> SEG["segment NA -> CohortError, AC-5, before fill"]
    SF --> G["guard: known cell -> NA/pd.NA = MODIFIED, AC-6"]
    EV["evaluate"] -.-> R1["per-call reference copy, test only, R-1"]
    classDef added stroke-dasharray:5 5
```

| # | Expected (from spec) | Status | Evidence |
|---|---|---|---|
| AC-1 | wrongly typed user_id / segment / vtd_d30 → `SourceDataError` naming the column | ✓ HIGH | `test_core_hardening__ac_1_…` (tests/test_data.py:143), green locally at f2cfd41 |
| AC-2 | negative VTD kept, int `vtd_d14` loads as float | ✓ HIGH | `…__ac_2_negative_and_int_vtd_load_as_float` (tests/test_data.py:153) |
| AC-3 | reference: bad `horizon_days`/`vtd`, missing `market` → `SourceDataError` | ✓ HIGH | `…__ac_3_…` (tests/test_data.py:171) |
| AC-4 | reference with allowed NAs returned unchanged | ✓ HIGH | `…__ac_4_…` (tests/test_data.py:180) |
| AC-5 | NA segment → `CohortError(rule="segment")` at check, load and fixture, fill never called | ✓ HIGH | tests/test_data.py:190, tests/test_fixtures.py:181 |
| AC-6 | known cell blanked (Float64 or float64) → `KnownCellModified MODIFIED`, and the clean fill builds | ✓ HIGH | `…__ac_6_…` (tests/test_fixtures.py:208) |
| R-1 | each call gets its own reference copy (regression test) | ✓ HIGH | `test_core_hardening_reference_copied_per_call` (tests/test_evaluate.py:105) |
| — | (not in spec) type check runs before the duplicate-user and `days_observed` checks, so it changes which error wins | + | src/ltv/data.py:54 vs :57 |

## Needs you
1. **No CI runs the tests.** The only check on the PR is GitGuardian. The "51 passed" result comes from my local `uv run pytest -q` run at `f2cfd41`.
   → **Suggest: accept the local run for this merge, and open a separate issue for a pytest workflow** (HIGH: I re-ran it at headRefOid and got 51 passed, 0 skipped)
   alt: hold the merge until a test workflow exists and passes.
2. **The red check was done by hand, outside the spec-gate red/green workflow** (PR body, "Process").
   → **Suggest: accept it.** The PR says the owner made this call, and the AC tests clearly test the new behavior. (MED: "fails on main" in the PR's table is UNBACKED, and I did not re-run the tests against `main`'s `src/`.)
   alt: re-run the new tests against `main` before merging to confirm they fail there.
3. **An existing test was edited without the author** (tests/test_data.py:95). The fixture moved from a `horizon` column to the spec's reference schema. It still asserts exact frame equality, so it was not weakened.
   → **Suggest: accept it**, because the new type checks need it (HIGH: the assertion is unchanged and the test passes)
   alt: ask the author to confirm the rename.

<details><summary>Evidence · Not verified · Drift · Rollout</summary>

**Verified**
- "51 passed": `uv run pytest -q` at f2cfd41 gave 51 passed, 0 skipped. VERIFIED (local re-run, not CI).
- QA "both real parquet files still load": I ran the spec's QA command. The cohort has 17 float64, 2 str and 1 int64 columns. The reference dtypes match the spec table. VERIFIED (local re-run).
- `tests/test_fixtures.py tests/test_evaluate.py`: 22 passed. VERIFIED.
- "Fails on main" for each AC: UNBACKED.
- The PR listed plain `int64` `ftd_count` as not verified. I ran a probe by hand: it is accepted, and a bool `vtd` is rejected with "column vtd has type bool, expected real". VERIFIED by hand, still no test for either.

**Not verified**
- The new ACs failing against `main` (red).
- Bool rejection for `vtd_dN` and reference `vtd` has no test. I only checked `vtd` by hand.
- The tests check that the message names the column, not that it names the type found, which the spec also asks for.
- No test covers the null check on non-null reference columns (data.py:171).
- No test covers pandas `StringDtype` text columns.
- No test covers choosing the first offending user when two users have an NA segment.
- No test covers a missing cohort column at load raising `SourceDataError` instead of `CohortError(COLUMNS)`. The spec's Contract asks for this, but no test checks it.

**Drift**: None. Only the 6 in-scope files are touched, nothing in the never-touch paths, no new suppressions, and no skips or weakened asserts. One existing test was edited (item 3), and its assertion is unchanged.

**Rollout**: One commit, no data migration, no flag, so a plain revert undoes it. After merge, watch the first runs of any notebook or script that loads `data/`. A source file with a new dtype will now fail loudly at load.

**Audit**: done by an independent sub-agent with fresh context, read-only, without the PR body.

**Also open**: None.

</details>

---

Do you want me to post this card as a comment on PR #14?

### Me (2026-12-05T08:09:49)

explain why we need `frontier.py` , `continuation.py`, `tail.py`, and `compose.py`

the shape im thinking about is like just having `base.py` that fix the contract, and add one python module per scenario generation function.
and each module will be the place only holding that case specific logic.

i think its just simple code. why we need those?
