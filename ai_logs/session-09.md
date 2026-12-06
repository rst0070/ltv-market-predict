## Session 9: 2026-12-05T07:36 UTC (eeca3078)

### Me (2026-12-05T07:36:11)

<command-message>wonbin:spec-to-code</command-message>
<command-name>/wonbin:spec-to-code</command-name>
<command-args>https://github.com/rst0070/ltv-market-predict/issues/13</command-args>

### Claude (2026-12-05T07:36:35)

Spec parses cleanly: one PR with 6 ACs. Next I'll write the gate config, then the red tests.

### Claude (2026-12-05T07:37:47)

As expected, five AC tests fail and AC-4 passes. I'll check that the failures are assertion failures, then commit red and let the gate rule.

### Claude (2026-12-05T07:38:06)

I stopped at PR 1's `check-red`: the gate returned **ALREADY_SATISFIED** (exit 3), so I opened no PR and changed no source code.

**Gate output, verbatim:**
```
ALREADY_SATISFIED
- tests.test_data::test_core_hardening__ac_4_reference_with_na_in_nullable_columns_is_unchanged passes at red: AC-4 may already hold, or the test has an expected-fail marker (test.fails, test.failing, should_panic): remove it. Otherwise change no source; report it
```

**Why:** AC-4 says a reference file with NA in `ftd_count`, `vtd` and `value_type` loads unchanged. That's already true, because `load_reference` today just reads the file and returns it. The test has no skip or expected-fail marker. It's the same situation as the per-call reference copy check, which you already moved out of the ACs into a regression test.

**What exists now:**
- Branch `feat/core-hardening` has one local red commit, `ab27478`, which is not pushed. It holds the tests for all six ACs, plus:
  - an update to `test_load_reference_returns_frame_unchanged` so it uses the real reference columns;
  - `MutatesEvidence` in `tests/stubs.py` now also records `evidence.reference`;
  - the regression test `test_core_hardening_reference_copied_per_call`.
- The other five AC tests fail at red on assertions, as they should. For AC-6, the plain-float64 half already raises today, but the nullable `Float64` half doesn't, so the test as a whole fails correctly.
- The gate config is at `.git/spec-gate/core_hardening/config.json`: pytest via `uv run pytest -q`, no linter, and `pyproject.toml`, `uv.lock` and `**/conftest.py` locked against edits. I've already switched the gate's temporary push check back off.

**Decision for you:** the spec needs a change to AC-4 before this can continue (`wonbin:spec-discuss` can do it). Either:
1. Move AC-4 to the Verification plan as a regression test, the way you handled the reference copy check. The existing `test_load_reference_returns_frame_unchanged` covers part of it already.
2. Or reword AC-4 so it fails today. For example: NA is accepted in `ftd_count`, `vtd` and `value_type` but rejected in `horizon_days`.

After the spec changes, the red commit has to be redone, because the gate ties it to the spec's hash. Delete the branch (`git branch -D feat/core-hardening`) and rerun `/wonbin:spec-to-code` on #13. Most of the test code can be reused.
