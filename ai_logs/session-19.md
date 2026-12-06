## Session 19: 2026-12-05T11:53 UTC (0977d86a)

### Me (2026-12-05T11:53:12)

<command-message>wonbin:spec-to-code</command-message>
<command-name>/wonbin:spec-to-code</command-name>
<command-args>@docs/specs/baseline.md</command-args>

### Claude (2026-12-05T11:53:38)

Spec parses cleanly. I checked that the OLS fit matches the published A/B values within 0.01 (A/aurora D300 is 27.044 vs 27.05). Next I'm writing the gate config.

### Claude (2026-12-05T11:54:39)

All 9 fail on assertions. Before freezing the tests, I'll draft the implementation to make sure the tests themselves are right, then put the stub back for the red commit.

### Claude (2026-12-05T11:54:54)

All 9 pass with the draft. One fix: guard the OLS against a single point (`min_points=1`). Then I'll run the QA check from the spec.

### Claude (2026-12-05T11:55:01)

The QA output matches the spec's table. Now restoring the stub and committing red.

### Claude (2026-12-05T11:55:18)

check-red PASS. Now the green commit.

### Claude (2026-12-05T11:55:26)

check-green PASS (82 source lines, budget 350). Writing the PR body and opening the PR.

### Claude (2026-12-05T11:55:59)

I built PR 1 of the baseline spec, and it's open as a draft: https://github.com/rst0070/ltv-market-predict/pull/20

The gate passed every step: check-red (9 tests failing on their assertions), check-green (9 passing, whole suite green, 82 source lines against a 350 budget), and open-pr. The gate also put the git hook setting back the way it was.

**Setup.** The tests run with `uv run pytest -q`. The repo has no linter, so the gate config has none. It also locks `pyproject.toml`, `uv.lock` and `conftest.py` against changes in this PR. The branch is `feat/baseline`.

**What was built.** `Baseline` is in `src/ltv/strategies/baseline.py`, with one test per acceptance criterion in `tests/test_baseline.py`. Before committing the tests I ran a draft implementation against them, so I knew the tests were right before they were frozen. I also ran the spec's QA command on the real data, and the results match the table in the spec:
- **Fitted segments, D360:** aurora 74.41, borealis 7.11, cobalt 26.43, dune 58.09.
- **Flat stretches:** borealis stays at 4.47 and cobalt at 14.08 through D150.
- **No estimates:** ember, fjord, grove and harbor are unavailable at all 17 horizons.

**Decisions the spec didn't cover** (also listed in the PR under "Needs a human"):
- **One reliable point:** with `min_points=1` and a single reliable horizon, the trend line can't be fitted, so I made it flat at that point instead of raising an error. No test covers this.
- **True/False thresholds:** these are rejected, because Python would otherwise accept them as whole numbers.
- **No numpy:** the trend fit is written in plain Python, so numpy isn't added as a dependency.
- **"Unavailable" reasons:** these name both pairs of numbers, the horizon's user count with `min_ftd` and the reliable count with `min_points`. The AC-4 test accepts either pair, as B-4 allows.

**Not tested:**
- The tests only check the published A/B values for A/cobalt and A/aurora. The other three segments with published extrapolations (A/borealis, B/aurora, B/harbor) aren't checked.
- Whether production used a running max or PAVA averaging is still open, as the spec already notes.

### Me (2026-12-05T15:04:43)

check the comments on the PR. fix and push

### Claude (2026-12-05T15:04:58)

The review has 12 inline comments, a summary with two more gaps, and two decisions from you: keep abstaining, and the Contract's "and" rules. I'll handle all of them.

### Claude (2026-12-05T15:05:11)

Now the tests.

### Claude (2026-12-05T15:05:32)

All 73 pass. Now the spec edits you asked for: B-4 says "and", and the Decisions line about departing from the A/B reference.

### Claude (2026-12-05T15:05:50)

I fixed everything in the review and pushed it to PR #20 as commit `43e20ed`. All 73 tests in the suite pass.

**Your two decisions**
- **Too few reliable horizons:** Baseline still abstains. I added a line to the spec's Decisions saying the A/B reference publishes raw curves for A/harbor, A/grove and B/borealis, and that Baseline deliberately doesn't.
- **"Unavailable" reason:** the Contract's "and" now rules. The AC-4 test needs both the horizon's user count with `min_ftd` and the reliable count with `min_points`, and B-4 in the spec now says "and". The code already wrote both, so it didn't change.

**Tests**
- **AC-7** now reads all five A/B segments with extrapolated values from the reference file, instead of hard-coding two.
- **New AC-1 test:** it checks that the 500-user threshold splits "observed" from "extrapolated" in the published A/B rows.
- **AC-3** now has a case where the running max holds an extrapolated value up, and a case with `min_points=1`.
- **AC-2 and AC-3** now check what the "observed" and "extrapolated" reasons say. Before, replacing a reason with `"x"` still passed.
- **AC-8** has a docstring saying it only pins Baseline's own output and is not evidence it matches production.
- **AC-9** uses `pytest.raises(match=field)`, so it checks which setting raised the error.
- `len(HORIZONS)` replaces the hard-coded 17 and 11.

**Code tidy-ups, same behaviour:** both running-max passes now go through one helper, the `(count, mean)` tuple is split into named `counts` and `means`, `HorizonEstimate` is built with keywords, and the input check has a type annotation.

**Two things to know:**
- **Gate trail broken:** these fixes changed tests after the red commit, which the gated process doesn't allow. I did it because you asked for the review fixes. It also means the red commit's recorded spec hash no longer matches the spec on this branch, so that commit is only a record of the original red step now.
- **Spec edited in this PR:** `docs/specs/baseline.md` wasn't in the PR plan's scope, but the review asked for these spec changes here.

I didn't reply to or resolve the review threads on GitHub.
