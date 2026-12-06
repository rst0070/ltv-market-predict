---
id: core_contract
status: ready
owner: Wonbin Kim
---

# Code structure: Cohort, strategy contract, fixtures, evaluator

> Partly superseded by [two_tests.md](two_tests.md): scenario fixtures are removed, `Evidence` is now `(segment, target points, reference)`, and `Strategy.estimate` takes only the evidence.

## Intent
I need a codebase where the estimation logic for Market C VTD curves is written as interchangeable strategies, and checked by integrity tests and fixture-based evaluation (docs/approach.md §1, §2).
This spec builds only the contracts and the harness that enforces them. No estimation logic and no fixture generators are built here.
After this lands, adding a strategy or a fixture means implementing one interface, and scoring it takes one call.

## Shape

```mermaid
flowchart LR
  P["data/*.parquet"] --> L["load: mask immature cells"]
  L --> CO["Cohort (user level, NA = not observed)"]
  L --> RF["reference (A/B curves)"]
  CO --> E["Evidence = cohort + reference"]
  RF --> E
  E --> S["Strategy.estimate(evidence, segment) (ABC only)"]
  S --> C["Curve = 17 HorizonEstimates"]
  C --> V["check_curve"]

  CO --> SF["scenario_fixture(fill) (guard + truth)"]
  SF --> F["Fixture = (known Evidence, truth cells)"]
  F --> EV["evaluate(strategy, fixtures)"]
  S -.runs inside.-> EV
  EV --> R["score table: per fixture x segment x horizon"]
```

The source extract carries a value in every immature cell. All 152,310 immature cells in Market C are non-null, and only `days_observed` distinguishes them from observed cells. Loading masks those cells to NA, so from then on "NA" means "not observed yet" and no other code needs to apply the maturity rule.

`Evidence` is plain data: the cohort and the reference curves, with no methods and no derived views. All estimation calculation, including per-cell counts and means, happens inside a strategy. The only calculation outside strategies is in evaluation (truth means and `known_ftd_count`), which measures a strategy and is not estimation logic.

The harness pieces (`load_cohort`, `scenario_fixture`, `evaluate`) are in scope because they make the contract checkable, and they involve no judgement about how to estimate. They are tested with a stub strategy and a stub fill that live in `tests/`.

```diff
+ src/ltv/
+   horizons.py      HORIZONS
+   data.py          load_cohort() -> Cohort, load_reference() -> DataFrame
+   evidence.py      Evidence (cohort, reference)
+   strategy.py      HorizonEstimate, Curve, Strategy (ABC), check_curve()
+   fixtures.py      Fixture, scenario_fixture(...)
+   evaluate.py      evaluate(strategy, fixtures) -> ScoreTable
+ tests/             test_data, test_contract, test_fixtures, test_evaluate, stubs (stub strategy, stub fill)
+ pyproject.toml     uv project, pytest
```

Behaviors:

- **B-1** Loading produces a Cohort where `vtd_dN` is NA exactly when `days_observed < N`. Mature values come through unchanged, and a null mature cell in the source raises `SourceDataError`.
- **B-2** `check_curve` accepts a curve only if it has 17 horizons in order, every source is one of the five `source` values, every value is None or a real number (not bool or str), `value is None` exactly when `source == "unavailable"`, every reason is a non-blank str, and no value is NaN or ±inf. Otherwise it raises `ContractError`, whose `rule` names the first violated rule.
- **B-3** `scenario_fixture(fill)` accepts a fill that writes values only into NA cells, and raises `KnownCellModified` if any non-NA cell changes. Its truth is the mean over all filled users at every cell.
- **B-4** `evaluate` checks every curve with `check_curve`, runs one strategy on every fixture and segment (each call gets its own deep copy of the fixture's evidence), and returns one row per truth cell, with `known_ftd_count` (the number of non-NA users at that cell in the strategy's input). Abstentions are recorded as abstentions, not as errors.

## Contract

Constants

- `HORIZONS = (7, 14, 20, 30, 40, 50, 60, 90, 120, 150, 180, 210, 240, 270, 300, 330, 360)`
- There is no global support threshold. Each strategy decides its own support rule.

Cohort (a validated DataFrame, one row per user)

| column | type | meaning |
|---|---|---|
| user_id | str | unique |
| segment | str | |
| days_observed | int >= 0 | days from FTD to the snapshot |
| vtd_d7 … vtd_d360 | float or NA | cumulative VTD. NA exactly when `days_observed < N`. Negative values are valid. |

- Invariant: `vtd_dN` is NA ⇔ `days_observed < N`, for every user and every horizon.

Evidence (frozen)

- `cohort: Cohort`, the whole of Market C as the strategy may see it: every user of all eight segments, not only the segment being estimated
- `reference: DataFrame`, the whole A/B reference frame unchanged from `markets_ab_reference_curves.parquet`, including segments that are absent from C
- The `segment` argument says which curve to produce. A strategy may read other segments as evidence (for example to pool them), and its reasons say so when it does.
- It has no methods and no derived fields.

HorizonEstimate (frozen)

- `horizon: int`
- `value: float | None`. None means the value was deliberately left unavailable.
- `source: Literal["observed", "c_extrapolated", "reference", "combined", "unavailable"]`
- `reason: str`, non-empty

`Curve = tuple[HorizonEstimate, ...]`, one per horizon in HORIZONS order.

Strategy (ABC)

- `name: str`, unique across strategies. A concrete subclass that does not set a non-blank `name` raises `TypeError` when it is defined.
- `estimate(evidence: Evidence, segment: str) -> Curve`
- Deterministic: the same evidence and segment give the same curve. A strategy keeps no state between calls.
- A strategy owns all of its calculation, including counts and means from the cohort.
- This spec ships no concrete strategy in `src/`.

`check_curve(curve) -> None` raises `ContractError` for the first violated rule (B-2). `ContractError.rule` is a `Rule` (a `StrEnum` in `strategy.py`, the one place the names are defined), checked in this order:

| rule | the curve breaks it when |
|---|---|
| `horizons` | the horizons are not exactly HORIZONS, in order |
| `source` | a source is not one of the five `source` values |
| `value_type` | a value is neither None nor a real number (bool and str are rejected) |
| `unavailable` | `value is None` does not match `source == "unavailable"` |
| `reason` | a reason is not a str, or is blank |
| `nan` | a value is NaN |
| `inf` | a value is +inf or -inf |

Fixture (frozen)

- `id: str`, unique. `evaluate` raises `DuplicateFixtureId` (`.ids`: the sorted duplicated ids) before any strategy call when two fixtures share an id.
- `kind: Literal["backtest", "scenario"]`. `backtest` is reserved for the follow-up spec that builds the backtest builder.
- `known: Evidence`, what the strategy sees
- `truth: Mapping[tuple[str, int], tuple[float, int]]`, where (segment, horizon) maps to (true mean, number of users behind it)

Builder

- `scenario_fixture(cohort, reference, fill: Callable[[Cohort], DataFrame], id: str) -> Fixture`. `fill` returns the same rows and columns with every NA cell filled. A fill that leaves an NA cell or changes a non-NA cell raises `KnownCellModified`. The known part is the input cohort itself. The fill's output is used only to compute truth, and it never reaches a strategy.

ScoreTable (a DataFrame, one row per (fixture, segment, horizon) in that fixture's truth, ordered by fixture as given, then segment sorted, then horizon ascending; columns in the order below, as `SCORE_COLUMNS`)

| column | meaning |
|---|---|
| fixture_id, kind, segment, horizon | |
| strategy | `Strategy.name` |
| estimate, source | from the curve |
| truth, truth_n | from the fixture |
| known_ftd_count | non-NA users at that cell in `known.cohort` |
| abs_err, pct_err | NA when the strategy abstained. `pct_err` = abs_err / abs(truth), NA when truth == 0. |
| outcome | `Outcome.VALUED` or `Outcome.ABSTAINED` (a `StrEnum`, equal to `"valued"` / `"abstained"`) |

Invariants

- Only `data.py` reads `data/*.parquet`, and it is the only place the maturity mask is applied.
- `evaluate` calls `check_curve` on every curve before scoring, and a contract violation fails the run.
- `evaluate` passes each `estimate` call its own deep copy of the evidence, because `Evidence` is frozen only one level deep: a strategy that changes the cohort or reference in place must not affect any other call.
- A fixture's `known.cohort` satisfies the Cohort invariant.

## Acceptance criteria
They live under each PR in the PR plan.

## Scope
In: `src/ltv/**`, `tests/**`, `pyproject.toml`, `uv.lock`, `docs/specs/core_contract.md`
Out of scope: any concrete strategy, including Baseline; any fixture generator, including the backtest builder and scenario fills (whales, shape changes, sparse segments); the segment-assignment table; the extreme-value analysis; the notebook; the written summary; ai_logs.
Never touch: data/**
Change budget: per PR, below.

## Open questions
None

## PR plan

### PR 1: Project setup and Cohort load
Base: main
Scope: pyproject.toml, uv.lock, src/ltv/__init__.py, src/ltv/horizons.py, src/ltv/data.py, tests/test_data.py
Budget: 200 lines
AC-1 (B-1) Given a user with days_observed 30 and a non-null source vtd_d60, when the cohort is loaded, then vtd_d30 keeps its source value and vtd_d60 is NA.
AC-2 (B-1) Given the real Market C data, when the cohort is loaded, then segment_aurora has 6188 non-NA vtd_d7 values, 615 non-NA vtd_d180 values and 0 non-NA vtd_d210 values, and every cell satisfies NA exactly when days_observed < N.
AC-3 (B-1) Given a source row with days_observed 60 and a null vtd_d30, when the cohort is loaded, then SourceDataError is raised and names the user and horizon.

### PR 2: Evidence and strategy contract
Base: PR 1
Scope: src/ltv/evidence.py, src/ltv/strategy.py, tests/test_contract.py
Budget: 150 lines
AC-4 (B-2) Given a curve with 16 horizons, or a None value with a source other than unavailable, or an empty reason, or a NaN value, when check_curve runs, then ContractError is raised and its `rule` names the broken rule, and a well-formed 17-horizon curve passes.

### PR 3: Fixture type and scenario guard
Base: PR 2
Scope: src/ltv/fixtures.py, tests/test_fixtures.py, tests/stubs.py, src/ltv/data.py, tests/test_data.py (`check_cohort` / `CohortError`, added in #6's review by owner decision)
Budget: 200 lines
AC-5 (B-3) Given a stub fill that writes values only into NA cells, when a scenario fixture is built, then known.cohort equals the input cohort and truth holds, at every cell, the mean over all filled users of that segment and their count.
AC-6 (B-3) Given a stub fill that changes one non-NA cell, or leaves one NA cell, when a scenario fixture is built, then KnownCellModified is raised.

### PR 4: Evaluator
Base: PR 3
Scope: src/ltv/evaluate.py, tests/test_evaluate.py, tests/stubs.py
Budget: 200 lines
AC-7 (B-4) Given two fixtures and a stub strategy that values some truth cells and abstains on others, when evaluate runs, then the score table has one row per truth cell of each fixture with known_ftd_count filled, valued rows carry abs_err and pct_err, and abstained rows have outcome abstained with NA errors.
AC-8 (B-4) Given a stub strategy that returns a malformed curve, when evaluate runs, then ContractError is raised and no score table is returned.
AC-9 (B-4) Given a stub strategy that changes `evidence.cohort` in place, when evaluate runs it on two segments, then the second call sees the cohort unchanged, and so do the fixture and the caller.

## Verification plan
- Implementer: `uv run pytest -q`. Each AC has one test named `core_contract__ac_<n>` (for example `test_core_contract__ac_3`).
- QA pass: with both parquet files in `data/`, run `uv run python -c "from ltv.data import load_cohort; c = load_cohort(); print(c.groupby('segment')[['vtd_d7', 'vtd_d180', 'vtd_d360']].count())"`. Check that the counts match the matured-user counts (for example, aurora has 6188 / 615 / 0, harbor 19 / 9 / 5). Then run `uv run pytest -q tests/test_evaluate.py` to see the stub strategy scored end to end.

## Decisions
- Scope is contracts plus the harness that enforces them (load, scenario guard, evaluator), because those involve no estimation judgement and make the contract checkable. Concrete logic and fixture generators come in later specs.
- Immature cells are masked to NA at load, because the source fills all 152,310 immature cells with plausible values (96% equal the last observed value), so a naive aggregate gives a smooth, wrong curve without failing.
- Evidence holds only the cohort and the reference, with no observed table or derived view, because all estimation calculation belongs to strategies and a derived view in Evidence is processing logic in the wrong place.
- Evidence holds the whole market, not one segment, because a strategy that borrows across segments must see them, and fixtures shift or fill the whole cohort at once.
- There is no global support threshold, because 500 is the production rule that Baseline reproduces, and other strategies are not bound to it.
- There is no separate type for filled data. The fill's output exists only inside `scenario_fixture`, where it is turned into truth values. A strategy only ever sees a Cohort, whether the data is real or comes from a fixture.
- "Correct abstention" has no scoring rule in this spec. The evaluator records `valued` or `abstained` with the error and `known_ftd_count`, which is enough to compare coverage and accuracy. A rule (for example, "abstaining is correct when the best available guess misses the truth by more than X%") needs a judgement call, so it waits until a second strategy gives real disagreements to set X on.
- Scenario truth covers every cell, and scores carry `known_ftd_count`, because results can then be split by how much support the input had, without building a threshold into the evaluation.
- `check_curve` also rejects an unknown source, a non-number value and ±inf, and `ContractError` carries `.rule`, so that a bad curve fails as a contract error with a name a test can assert on, not as a `TypeError` or a silently accepted value (owner decision in PR #4's review).
- `evaluate` deep-copies the evidence for each call, because a frozen `Evidence` still holds mutable DataFrames (owner decision in PR #4's review).
- `scenario_fixture` checks its input with a shared `check_cohort` in `data.py` that raises `CohortError` (`.rule`: `columns`, `immature_value`, `mature_na`) and never masks, and a fill that writes ±inf raises `KnownCellModified` with `Change.NONFINITE` (owner decisions in PR #6's review).
- `evaluate` rejects duplicate fixture ids with `DuplicateFixtureId`, because it is the only place that sees the whole fixture set, and duplicate ids would make ScoreTable keys ambiguous (owner decision in PR #8's review, option A).
- In the ScoreTable, NA is a float NaN, an abstention is `value is None`, and `known_ftd_count` is counted on the fixture's own `known.cohort`, not on the copy a strategy received (accepted from #8's merge decision).
- Stub strategies and stub fills live in `tests/` only, because this spec ships no real logic in `src/`.
- The project uses uv, pytest and pandas, because uv is already installed and pandas reads the supplied parquet.
- Carried to the follow-up spec (Baseline + backtest), already agreed here: Baseline takes `min_ftd=500` as its own parameter; `backtest_fixture(cohort, reference, k, truth_min_ftd=500)` shifts `days_observed - k`, drops users below 0, masks again, and takes truth at cells with `ftd_count >= truth_min_ftd` today; Baseline fits its trend as vtd against horizon_days over the monotone-adjusted points.
