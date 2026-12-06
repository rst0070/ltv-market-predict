## Session 15: 2026-12-05T11:28 UTC (bb210e4d)

### Me (2026-12-05T11:28:52)

This is chore task.
we are gonna add CI to run tests in this repo - github action.

check the repo, and show me your plan for this

### Claude (2026-12-05T11:29:10)

I looked through the repo. Here's what CI has to work with:

- **Tooling:** the project uses `uv` (there's a `uv.lock`), needs Python 3.11 or newer, and the only dev dependency is `pytest`.
- **Tests:** there are 55 tests in `tests/`, and they all pass locally (`uv run pytest`, about 1.4s).
- **CI today:** there's no `.github/` folder, so nothing runs yet.
- **Data:** `data/*.parquet` is gitignored. Some tests in `tests/test_data.py` use a `needs_real_data` marker and skip when `data/market_c_user_level.parquet` is missing. That means in CI they'll show as **skipped**, not failed.
- **No lint setup:** there's no ruff or mypy config, so the first version only runs tests.

## Plan

I'd add one file, `.github/workflows/test.yml`:

```yaml
name: test
on:
  push:
    branches: [main]
  pull_request:

jobs:
  pytest:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        python-version: ["3.11", "3.12"]
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v5
        with:
          enable-cache: true
      - run: uv sync --locked --python ${{ matrix.python-version }}
      - run: uv run pytest -q -rs
```

Why each piece is there:
- **Triggers:** every PR, plus pushes to `main`. That avoids running twice on feature branches.
- **`uv sync --locked`:** CI fails if `uv.lock` no longer matches `pyproject.toml`, so the lockfile has to stay up to date.
- **Python 3.11 and 3.12:** 3.11 is the lowest supported version and 3.12 is current. I can drop this to a single version if you'd rather keep CI cheaper.
- **`-rs`:** prints why each skipped test was skipped, so it's visible that the real-data tests didn't run.

**Branch and PR:** a new branch `chore/ci-tests` off `main`, one commit (`ci: run pytest on PRs and main`), then a PR. I'd watch the first run to confirm it passes.

**Left out on purpose:** linting, a coverage gate and branch protection. You can add "require the check to pass before merging" yourself in the GitHub settings once the workflow exists.

Two things to decide:
1. Python versions: both 3.11 and 3.12, or just one?
2. Should I branch off `main` (my suggestion), or stay on the current `feat/scenario-fills` branch?

### Me (2026-12-05T11:29:57)

just python 3.12

make new git worktree and open PR from there

### Claude (2026-12-05T11:30:57)

I opened PR #17 from a new worktree, and its first CI run passed: https://github.com/rst0070/ltv-market-predict/pull/17

- **Worktree:** `/Users/rst/workspace/ltv-market-predict-ci`, on a new branch `chore/ci-tests` based on `origin/main`. Your `feat/scenario-fills` checkout wasn't touched.
- **Change:** one file, `.github/workflows/test.yml`. It runs on every PR and on pushes to `main`, using Python 3.12 only. It sets up `uv` with caching, runs `uv sync --locked`, then runs `uv run pytest -q -rs`.
- **Tests:** in the clean worktree, 49 passed and 2 were skipped. That's fewer than the 55 earlier because `main` doesn't have your scenario tests yet. The 2 skipped are the tests in `tests/test_data.py` that need the gitignored parquet file. They'll be skipped in CI too, and the reason shows in the log.

Once this is merged, you can make the `pytest` check required before merging in the GitHub branch settings. To clean up afterwards, run `git worktree remove ../ltv-market-predict-ci`.
