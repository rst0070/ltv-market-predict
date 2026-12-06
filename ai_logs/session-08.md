## Session 8: 2026-12-05T07:33 UTC (8d374f61)

### Me (2026-12-05T07:33:38)

<command-message>wonbin:spec-to-code</command-message>
<command-name>/wonbin:spec-to-code</command-name>
<command-args>https://github.com/rst0070/ltv-market-predict/issues/13</command-args>

### Claude (2026-12-05T07:34:00)

I've read the spec (#13), the gate and the code. Before writing tests I found a conflict between the spec and the gate.

### Claude (2026-12-05T07:34:43)

I stopped before starting anything: no branch, no commits, and the gate's `start` step never ran, so no hook was installed.

**Why I stopped:** spec #13 parses cleanly, but it conflicts with the gate at PR 1's red step.
- The spec's Decisions say: "`evaluate` already deep-copies the whole evidence, so AC-7 should pass against it". It also keeps `evaluate.py` out of scope.
- The gate requires every AC test to fail at red. A test that passes makes check-red return `ALREADY_SATISFIED` ("passes at red: AC-N may already hold… change no source; report it"), and that stops the run before any PR is opened.
- I can't move AC-7 myself, because I'm not allowed to change the spec's PR plan.

**What you need to change in #13:** take AC-7 out of PR 1's list.
- Turn B-5 into a check on existing behaviour under the Verification plan, for example a regression test named something other than `core_hardening__ac_7`.
- If you still want the test file to say `ac_7`, you'll need to renumber anyway: no new test may carry a token the PR's ACs don't list.

**Everything else is ready for the rerun:**
- Test command: `uv run pytest -q --junitxml={junit}`, with tests under `tests/**`.
- The repo has no lint command configured.
- `pyproject.toml` and any `conftest.py` will be protected from edits.
- The base is `main`.
- Commits will follow the repo's style: `test(<scope>): … [red]` / `feat(<scope>): … [green]`.

Once #13 is updated, rerun `/wonbin:spec-to-code https://github.com/rst0070/ltv-market-predict/issues/13`.

### Me (2026-12-05T07:35:05)

update the spec

### Claude (2026-12-05T07:35:22)

B-5 has to lose its behavior label too, because the parser rejects any `B-n` that has no AC. Editing the body now:

### Claude (2026-12-05T07:35:32)

Checking that the edited body parses before I push it to the issue:

### Claude (2026-12-05T07:35:37)

The edited spec parses with B-1 to B-4 and AC-1 to AC-6. Updating issue #13:

### Claude (2026-12-05T07:35:46)

I updated issue #13, and the gate's `parse` reads it cleanly: four behaviors (B-1 to B-4) and AC-1 to AC-6, all in PR 1.

What changed in the spec:
- **AC-7 and B-5 are gone.** The gate stops on any behavior with no AC, so B-5 had to go along with AC-7.
- **The reference-copy check is now a regression test.** It's named `test_core_hardening_reference_copied_per_call` and has no `__ac_` in its name, so the gate doesn't treat it as an AC. It sits in the Verification plan, and a note under Behaviors says it already passes and isn't a behavior change.
- **Wording updated:** the Shape diagram's node now says "regression test", and the two Decisions that named AC-7 now point at the new test.
- **New Decision:** it records why the check is a regression test instead of an AC, dated today.

Scope, budget and the other ACs didn't change. The old body is saved at `/private/tmp/claude-501/s/488244936645/scratchpad/spec13_orig.md` if you want to compare.

Should I rerun `/wonbin:spec-to-code` on #13 now?
