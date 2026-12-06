## Session 24: 2026-12-05T18:28 UTC (3a99d69b)

### Me (2026-12-05T18:28:19)

@docs/specs/scenario_futures.md write the codes. follow the spec but dont follow the PR plan. dont use spec-to-code skill. just write the code in this branch.

### Claude (2026-12-05T18:28:52)

Now writing the shared rule in `base.py`.

### Claude (2026-12-05T18:29:30)

Everything matches the Shape table except harbor, where the table says no_frontier for any `min_users`. Checking harbor's data:

### Claude (2026-12-05T18:30:26)

All 92 tests pass. Running a quick lint and checking the diff size:

### Claude (2026-12-05T18:30:30)

Ruff isn't configured for this repo, and the import-order warnings also fire on existing tests. I'll only format the files I created:

### Claude (2026-12-05T18:30:41)

I wrote the code from the spec on `feat/explore-notebook`, without following the PR plan. All 92 tests pass. Nothing is committed yet.

**What changed**
- **`src/ltv/scenario/base.py`**: added the three new reasons (`no_frontier`, `no_reference`, `nonpositive_anchor`) and the shared growth rule. That covers finding F, the same-user growth up to F, and filling each hidden cell with the user's last observed value plus the growth after it. `fill_with_growth` combines these, and each generator only supplies the growth past F.
- **`c_pace.py`** has `CPace(min_users=500)` and **`follow_ref.py`** has `FollowReference(reference, market, min_users=500, scale="relative")`. Neither imports the other. Both check their parameters when created and give names like `c_pace(min_users=500)` and `follow_A(min_users=500, scale=relative)`. `FollowReference` copies the reference curves when it is created, so later changes to the frame you passed in don't affect it.
- **Plateau is removed**, along with its test (`plateau.py`, `test_scenario_plateau.py`).
- **Tests**:
  - Each AC has a test named `test_scenario_futures__ac_1` to `ac_9`, plus a few extras: the order the errors are checked in, the reference copy, and bad `min_users` values.
  - `test_scenario_fills__ac_1` now runs every generator configuration on every real segment where it applies.
  - `test_scenario_base.py` uses `ConstantFill` instead of `Plateau`.
  - `tests/stubs.py` gained helpers for the AC-2 segment, a reference curve, and building truth from the real data.

**Checked against real data:** I ran every cell of the Shape table and the results match to 0.01. That includes aurora, borealis, cobalt, dune, ember, fjord and grove in all five configurations, every not-applicable reason, and the QA check that ember with `FollowReference(..., "A", min_users=100)` raises `nonpositive_anchor`.

**One mismatch in the spec:** the harbor row says `min_users` "any" gives no frontier. Harbor only has 19 users, so that only holds for `min_users` of 20 or more. At 19 or below, the contract's formula finds a frontier, and c_pace gives about -10.14 at D360. The code follows the contract, and the contract test uses `min_users=30` for harbor. You may want to change "any" to "≥ 20" in the table.

### Me (2026-12-05T19:46:50)

commit

### Claude (2026-12-05T19:46:55)

I committed the change to `feat/explore-notebook` as `606d5a9`: "feat(scenario): CPace and FollowReference futures, Plateau removed". It covers all 10 changed files under `src/ltv/scenario` and `tests`. Nothing has been pushed.
