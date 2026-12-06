## Session 7: 2026-12-05T07:27 UTC (5de106fa)

### Me (2026-12-05T07:27:56)

<command-message>wonbin:spec-discuss</command-message>
<command-name>/wonbin:spec-discuss</command-name>
<command-args>we are going to make simple spec covering issue #5 #9 #11
draft the spec. those are all small issues</command-args>

### Claude (2026-12-05T07:28:36)

I've read issues #5, #9 and #11, `src/ltv/data.py`, `src/ltv/fixtures.py`, `tests/stubs.py`, the AC-9 test, `docs/specs/core_contract.md` and the parquet column types. Here's the shape. Nothing is written to a file yet.

## Shape: `core_hardening` (closes #5, #9, #11)

```mermaid
flowchart LR
  P["data/*.parquet"] --> LC["load_cohort"]
  P --> LR["load_reference"]
  LC -->|"NEW: column type check"| SE1["SourceDataError"]
  LR -->|"NEW: column type check"| SE2["SourceDataError"]
  LC --> CC["check_cohort"]
  SF["scenario_fixture"] --> CC
  CC -->|"NEW rule: segment"| CE["CohortError"]
  SF --> G["guard"]
  G -->|"CHANGED: known cell set to pd.NA counts as modified"| KM["KnownCellModified MODIFIED"]
  EV["evaluate"] -.->|"test only: reference copied per call"| T["AC-9 stub"]
```

```diff
  src/ltv/data.py
    load_cohort()      + rejects wrong column types       -> SourceDataError
    load_reference()   + rejects wrong column types       -> SourceDataError
    CohortRule         + SEGMENT  (segment is NA or not a str)
  src/ltv/fixtures.py
    _guard             ~ a known cell that becomes NA/pd.NA -> Change.MODIFIED
  tests/stubs.py
    MutatesEvidence    + also records evidence.reference
```

**Expected types** (the source data matches these today):

| frame | column | accepted |
|---|---|---|
| cohort | user_id, segment | str, non-null |
| cohort | vtd_d* | real numeric, not bool (int is cast to float), NA allowed, negatives allowed |
| reference | market, segment | str, non-null |
| reference | horizon_days | int, non-null |
| reference | ftd_count | int, NA allowed (29 nulls today) |
| reference | vtd | real numeric, NA allowed (20 nulls today) |
| reference | value_type | str, NA allowed (20 nulls today) |

**Behaviors**
- **B-1** `load_cohort` raises `SourceDataError` naming the column when `user_id` or `segment` isn't str, or a `vtd_dN` column isn't a real number type. Negative VTD values still load.
- **B-2** `load_reference` raises `SourceDataError` naming the column when a column is missing or has the wrong type from the table above. Otherwise it returns the frame unchanged.
- **B-3** `check_cohort` raises `CohortError(rule=segment)` when any user's `segment` is NA. Both `load_cohort` and `scenario_fixture` therefore reject it before any truth is computed.
- **B-4** `scenario_fixture` raises `KnownCellModified(MODIFIED)` when a fill sets a known cell to `pd.NA`/NaN, including when the fill returns nullable `Float64` columns.
- **B-5** The evaluator's per-call copy check also covers `evidence.reference`: each call sees the reference unchanged. This is a test-only change, and `evaluate` itself already deep-copies.

**Decide (you)**
1. **PR split.** I'd do one PR, since the three changes together are about 120 lines. The alternative is three PRs, one per issue, each based on `main`.
2. **Where a NaN segment is rejected.** I'd add a `check_cohort` rule (B-3), which covers loading and fixtures in one place. The alternative is to check only in the fixture guard and leave loading alone.
3. **Integer `vtd` columns.** I assumed they're accepted and cast to float. The alternative is to reject anything that isn't float.

**Assumed**
- A wrong column type raises `SourceDataError` with the column name. No new error class and no `rule` enum.
- Type checks run before the maturity mask. A missing reference column counts as a type error (B-2).
- `ftd_count`, `vtd` and `value_type` in the reference may be NA, because the real file has nulls there.
- #11 gets a new test, `core_hardening__ac_n`. The existing `test_core_contract__ac_9` stays as it is, apart from the stub change.
- Spec id is `core_hardening`, owner Wonbin Kim, file `docs/specs/core_hardening.md`.

**Looked up**
- Cohort dtypes are `user_id`/`segment` str, `days_observed` int64 and `vtd_d*` float64. There are 0 null segments and 25,255 negative VTD cells.
- Reference dtypes are `market`/`segment`/`value_type` str, `horizon_days` int64, `ftd_count` Int64 and `vtd` float64.
- The guard's `modified = known & ~(after == before)` evaluates to `pd.NA` for a masked cell, and `.any()` skips it. That's the gap in #9.
- `truth` uses `groupby("segment")`, which drops NaN segments silently.
- `MutatesEvidence` already changes `reference` in place but records only `cohort`. The AC-9 test compares only `fixture.known.reference`, not what each call saw.

If anything here is wrong, point at it. Once the shape is right, I'll write the spec.

### Me (2026-12-05T07:29:30)

decisions:
1. yes one PR
2. yes `check_cohort` is the right place
3. yes accept

write the spec file

### Claude (2026-12-05T07:30:22)

I wrote the spec to `docs/specs/core_hardening.md`. It's still `status: draft`, and the lint passes. It isn't committed. It needs to be merged to `main` before `spec-to-code` can start PR 1.

## Decide (you)
1. **`segment` is now a required column.** `check_cohort` will fail with the `columns` rule on any frame that has no `segment` column. Your existing `check_cohort` test frames might not include it.
2. **NA segment at load raises `CohortError`, not `SourceDataError`.** That's because the check lives in `check_cohort`, as you decided. Is that the error type you want at load?
3. **Never touch list.** It's `data/**` plus `strategy.py`, `evidence.py` and `horizons.py`. `evaluate.py` is also outside Scope, so this PR can't change how evaluation copies evidence. Is that too tight?

## Decided without you
- **Error type:** a wrong column type raises the existing `SourceDataError` with the column named in the message. I didn't add a new error class or rule enum, because nothing downstream branches on which check failed.
- **Reference nulls:** `ftd_count`, `vtd` and `value_type` may be NA, because the real file has 29, 20 and 20 nulls in them.
- **Check order:** type checks run before the maturity mask. `CohortRule.SEGMENT` is checked after `COLUMNS` and before `IMMATURE_VALUE`.
- **#11's test:** it gets a new test, `core_hardening__ac_7`. `test_core_contract__ac_9` stays as it is, apart from the shared stub.
- **Budget:** 250 lines, against roughly 150 expected.
- **Out of scope:** null `user_id` checks, extra `days_observed` checks, and any change to `core_contract.md`.

## Shape → AC
| B | AC |
|---|----|
| B-1 cohort types | AC-1, AC-2 |
| B-2 reference types | AC-3, AC-4 |
| B-3 NA segment | AC-5 |
| B-4 pd.NA guard | AC-6 |
| B-5 reference copied per call | AC-7 |

Every behavior has an AC and every AC has a behavior.

## Not confirmed in code
- I haven't checked that the guard actually misses `pd.NA` on a nullable `Float64` fill. That comes from reading `~(after == before)`; I didn't run it.
- I haven't checked how pandas types a `str` column holding None. The spec relies only on `isna()`, so it shouldn't matter.

## Ready check
- ✓ `spec_parse.py parse` exits 0
- ✓ The Shape section matches what you agreed to, and your three decisions are recorded
- ✓ Each AC describes one observable result in Given/When/Then form
- ✓ There are no open questions
- ✓ There is an explicit Out of scope line
- ✓ The Verification plan names a runnable command: `uv run pytest -q`
- ✓ The Contract has no implementation steps

Every check passes. It stays draft until you settle the three items above, and then I'll set it to `ready`.

### Me (2026-12-05T07:30:37)

just remove the local file and lets open github issue as spec

### Claude (2026-12-05T07:30:45)

I opened the spec as GitHub issue #13: https://github.com/rst0070/ltv-market-predict/issues/13

I deleted the local file, and the working tree is clean again.

The issue body still says `status: draft`. Once you've settled the three open points, which are `segment` becoming a required column, which error a missing segment raises at load, and how far the "never touch" list reaches, edit the body to say `ready`. After that, `spec-to-code` can work from the issue directly.

### Me (2026-12-05T07:32:17)

what are the open points

### Claude (2026-12-05T07:32:24)

These are the three points from issue #13 that still need your call before it can go to `ready`. I've put my recommendation on each.

**1. `segment` becomes a required column in `check_cohort`**
Right now `check_cohort` only requires `user_id`, `days_observed` and the `vtd_d*` columns. Adding the missing-segment check means it also has to require `segment`, so any frame without that column fails with the `columns` rule. Some existing test frames passed to `check_cohort` may not have it and would need it added.
*Recommendation: require it.* The truth calculation groups by `segment`, so a cohort without that column can't be scored anyway.

**2. Which error a missing segment raises at load**
Because the check lives in `check_cohort`, a missing segment in the source file makes `load_cohort` raise `CohortError(rule="segment")`. Other bad source data, like wrong types or a duplicate `user_id`, raises `SourceDataError` instead. So a caller catching `SourceDataError` around `load_cohort` won't catch this one.
*Recommendation: keep `CohortError`.* Both errors are `ValueError`s, and the `rule` field tells the caller exactly what broke. The other option is to wrap it as `SourceDataError` at load, which costs a few more lines.

**3. How far the "never touch" list reaches**
It covers `data/**`, `strategy.py`, `evidence.py` and `horizons.py`. `evaluate.py` isn't in scope either, so this PR can't change how `evaluate` copies evidence. That's fine as long as the new reference test passes against today's code. Reading `evaluate.py`, it already deep-copies all of the evidence, so it should.
*Recommendation: keep it as is.* If the new test unexpectedly fails, that's a real bug, and it deserves its own issue rather than a quiet fix in this PR.

If you accept all three, I'll flip issue #13 to `status: ready` and add these to its Decisions section.

### Me (2026-12-05T07:32:55)

accept all three, flip it to ready

### Claude (2026-12-05T07:33:06)

Issue #13 is now `status: ready`: https://github.com/rst0070/ltv-market-predict/issues/13

I added your three decisions to its Decisions section:
- `segment` is now a required column in `check_cohort`.
- A missing segment at load raises `CohortError` with `rule == "segment"`.
- `evaluate.py` stays out of scope. If AC-7 fails against the current code, that gets its own issue.

The updated spec still passes the lint. When you want it built, run `spec-to-code` and point it at issue #13.
