## Session 12: 2026-12-05T11:11 UTC (747939b4)

### Me (2026-12-05T11:11:28)

<command-message>wonbin:spec-to-code</command-message>
<command-name>/wonbin:spec-to-code</command-name>
<command-args>https://github.com/rst0070/ltv-market-predict/issues/15</command-args>

### Claude (2026-12-05T11:12:19)

Now the tests and the stub fill.

### Claude (2026-12-05T11:12:42)

All four AC tests fail on their assertions. Committing red.

### Claude (2026-12-05T11:12:58)

Red passed. Now the implementation.

### Claude (2026-12-05T11:13:16)

All tests pass, and the spec's QA command gives the expected aurora truth: 10.2, 13.13, 13.97, 13.97. Tidying the error checks, then committing green.

### Claude (2026-12-05T11:14:02)

I opened draft PR #16 for issue #15's only PR in the plan: https://github.com/rst0070/ltv-market-predict/pull/16. It adds the `ltv.scenario` package and the `Plateau` fill, and the gate printed PASS at every step.

**Steps:**
- **Red:** commit `1c65920` adds four failing AC tests, one per acceptance criterion. Each failed on its assertion, not on a crash. The commit also adds stub source files in `src/ltv/scenario/`, which the gate allows and lists for the reviewer.
- **Green:** commit `8a9306f` makes all 55 tests pass. It changes 104 lines outside tests, against a budget of 200. No lint command is configured.
- **Manual check:** I ran the spec's check on the real data. The fill passes the fixture's guard, and aurora's truth at days 60, 120, 180 and 360 is 10.2, 13.13, 13.97 and 13.97, matching the spec.

**What got built:**
- `base.py` holds the shared contract:
  - `per_segment` returns a `Scenario`, which `scenario_fixture` takes as its `fill`.
  - A scenario raises `ScenarioNotApplicable` with reason `missing_fill` or `unknown_segment` before any fill runs.
  - Its name is built from the seed and each segment's fill name.
- `plateau.py`: each user keeps their last observed value, or 0 if they have none yet.
- The AC-1 test runs over every shipped generator (only `Plateau` for now), so it is also the spec's generic contract test.

**Choices the spec left open** (listed under "Needs a human" in the PR):
- **Name format:** `per_segment(seed=0; segment_aurora=plateau, …)`.
- **Random numbers:** each segment gets its own generator, seeded from the seed and the segment name. A single shared generator would let one segment's fill change another segment's random draws, which the spec rules out.
- **Several bad segments:** the error names the first one alphabetically, and missing segments are checked before unknown ones.
- **Negative seed:** raises a plain `ValueError` from numpy. The spec doesn't say what should happen, so nothing guards it.

**Not covered by any test:** how the seed affects a fill that actually uses random numbers, because `Plateau` doesn't use them.

The gate pushed the branch through its own hook and restored `core.hooksPath` afterwards. The gate config is in `.git/spec-gate/scenario_fills/` and was never committed.

### Me (2026-12-05T11:24:02)

check PR comments - fix and push

### Claude (2026-12-05T11:24:17)

Now applying the fixes.

### Claude (2026-12-05T11:24:34)

All 55 tests pass, and I checked each fix by hand. Committing and pushing.

### Claude (2026-12-05T11:24:42)

Now replying on each thread.

### Claude (2026-12-05T11:25:03)

The PR description still says negative seeds are unguarded. Updating that line.

### Claude (2026-12-05T11:25:16)

I fixed 6 of the 7 review comments on PR #16 and pushed them as commit `7b7011e`. All 55 tests pass. I replied on every thread, and updated the line in the PR description that said negative seeds were unguarded.

**Fixed:**
- **Scenario names could collide:** segment and fill names are now quoted in `Scenario.name`. The reviewer's example (`'p, b=q'` against two separate fills) now gives two different names.
- **Fill names were never checked:** as you decided, a fill class without a non-blank `name` now raises `TypeError` when it is defined, the same check `Strategy` uses. That also covers the related comment about checking each instance when the scenario is built.
- **Negative seed:** as you decided, `per_segment(..., seed=-1)` now raises `ValueError` right away instead of when the fixture is built.
- **Unclear names:** `parts`/`order` became `filled_parts`/`positions_parts`, with a comment on the reordering step, and `g` became `segment` in the contract test.

**Test files changed after red:** the new name check forced a change to the `ConstantFill` helper in `tests/stubs.py`, since it set its name per instance. It now builds a small subclass for each name, so the AC-3 test itself didn't change. I also renamed `g` in `tests/test_scenario_contract.py`. The spec-to-code run treats tests as frozen after red, but you asked for these review fixes.

**Not changed:** the shared `VTD_COLS` list. Adding it means editing `src/ltv/horizons.py`, which is outside this PR's scope in the spec. My reply on the thread suggests a small follow-up PR.

**Still needs your call** (from the review's top comment; I left both alone):
- Does the 200-line budget count test lines? The diff adds 219 lines in total, 104 of them outside tests. If tests count, two redundant asserts in `tests/test_scenario_base.py` can be cut.
- Should `docs/specs/scenario_fills.md` be committed in this PR or a later one?
