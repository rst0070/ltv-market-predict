## Session 3: 2026-12-05T05:24 UTC (c8cd255c)

### Me (2026-12-05T05:24:37)

read @README.md and @data/ASSIGNMENT_BRIEF.md . understand the all context around this project.

in this session we will discuss about defining code level structure for the project such as contract of strategy (the abstraction layer of the logic)

the final result of this session is github issue as spec /spec-discuss

### Claude (2026-12-05T05:25:55)

Facts are gathered. The repo has no code yet, so this draft builds on the README design, the brief and the data itself.

# Draft shape: code structure for strategies, fixtures and evaluation

## Flow

```mermaid
flowchart LR
  P["data/*.parquet"] --> L["load: users + reference"]
  L --> O["observed table (shared, tested once)"]
  O --> E["Evidence"]
  L --> E
  E --> S["Strategy.estimate(evidence, segment)"]
  S --> C["Curve = 17 HorizonEstimates"]
  C --> V["contract check"]

  L --> FB["fixture builders: backtest(k) / scenario(fill)"]
  FB --> F["Fixture = (known Evidence, truth cells)"]
  F --> EV["evaluate(strategy, fixtures)"]
  S -.runs inside.-> EV
  EV --> R["score table: per fixture x segment x horizon"]
```

The key seam is **`Evidence`**. A strategy never reads parquet and never builds the observed table itself. It receives one `Evidence` object, which comes either from today's data or from a fixture's known part. This is what lets one evaluator run any strategy on any fixture.

## Target shape

```diff
+ src/ltv/
+   horizons.py      HORIZONS = (7,14,20,...,360), RELIABLE_FTD = 500
+   data.py          load_users(), load_reference()
+   observed.py      build_observed_table(users) -> ObservedTable
+   evidence.py      Evidence (frozen) + Evidence.from_users(users, reference)
+   strategy.py      HorizonEstimate, Curve, Strategy (ABC), check_curve()
+   strategies/baseline.py   Baseline(Strategy)
+   fixtures.py      Fixture, backtest_fixture(users, ref, k), scenario_fixture(users, ref, fill)
+   evaluate.py      evaluate(strategy, fixtures) -> ScoreTable
+ tests/             test_observed, test_baseline, test_contract, test_fixtures, test_evaluate
+ pyproject.toml     (uv, pytest)
```

```diff
+ ObservedTable: rows (segment, horizon, ftd_count, vtd_mean, reliable)
+   ftd_count = #users with days_observed >= horizon
+   vtd_mean  = mean vtd_dN over those users (None if ftd_count == 0)
+   reliable  = ftd_count >= 500

+ @dataclass(frozen) Evidence:
+   users: DataFrame            # Market C user level, as the strategy may see it
+   observed: ObservedTable     # always build_observed_table(users)
+   reference: DataFrame        # A/B curves, unchanged

+ @dataclass(frozen) HorizonEstimate: horizon, value: float|None, source: Source, reason: str
+ Source = observed | c_extrapolated | reference | combined | unavailable
+ Curve = tuple[HorizonEstimate, ...]   # exactly HORIZONS, in order

+ class Strategy(ABC):
+   name: str
+   @abstractmethod estimate(self, evidence: Evidence, segment: str) -> Curve
+ check_curve(curve) raises ContractError

+ @dataclass(frozen) Fixture:
+   id: str; kind: backtest | scenario
+   known: Evidence
+   truth: dict[(segment, horizon), float]     # hidden cells only
+   fill = Callable[[users], users]            # scenario: writes only cells with days_observed < n

+ evaluate(strategy, fixtures) -> ScoreTable rows:
+   fixture_id, segment, horizon, estimate, source, truth, abs_err, pct_err, outcome
+   outcome = valued | abstained   (only on cells that have truth)
```

## Behaviors

- **B-1** The observed table counts a user at Dn only if `days_observed >= n`. A value in a later column for an immature user never affects `ftd_count` or `vtd_mean`.
- **B-2** A cell is `reliable` exactly when `ftd_count >= 500`.
- **B-3** Every strategy output passes `check_curve`: 17 horizons in order; `value is None` ⇔ `source == unavailable`; every reason is non-empty; no NaN.
- **B-4** Baseline reproduces the production method: it takes the reliable points, applies cumulative monotonicity, fits a linear trend only with ≥4 reliable points, floors extrapolated values at 0, then applies a final non-decreasing pass. With <4 reliable points it returns the reliable points as `observed`, and every other horizon is `unavailable` with a reason.
- **B-5** `backtest_fixture(k)` shifts the snapshot to `days_observed - k` and drops users with a negative result. Its truth is today's `vtd_mean` at cells that are reliable today but not reliable in the shifted data.
- **B-6** `scenario_fixture(fill)` produces a `known` part where every cell with `days_observed >= n` is identical to the real data. A fill that changes a known cell raises an error. Truth = the curve recomputed from all users after the fill, at the cells that are not reliable in today's data.
- **B-7** `evaluate` runs one strategy on every fixture and segment, and returns one row per truth cell. Abstentions are counted as abstentions, not as errors.

## Decide (you)

1. **Abstention scoring.** B-7 only records `abstained` and leaves judging to later. Do you want a rule fixed now, for example "abstaining is correct when |truth − best-available guess| > X"? Without one, "Behaviour" from the README can't be one number yet.
2. **Scenario truth.** Should truth cover every cell that is unreliable today, or only cells with ≥500 users after the fill? Scenarios exist to test long horizons, so I assumed every unreliable cell. Note that the truth for harbor (19 users) would then rest on generated data alone.
3. **Scope of this spec.** I put the skeleton + Baseline + backtest + the scenario *interface and guard* in, and left concrete scenario generators (whale, shape change, …) and the segment-assignment table out because they come from the "AI proposes, I approve" loop. Agree?

## Assumed

- Package `src/ltv/`, run with uv + pytest, pandas as the frame type.
- Observed VTD means the **mean per matured user**. The A/B reference `vtd` values are on the same scale (aurora D7: C 2.55, A 1.37, B 3.66).
- `Evidence.observed` is always derived from `Evidence.users`, never passed in separately, so a fixture can't build an inconsistent pair.
- Strategies are stateless and deterministic: same Evidence + segment ⇒ same Curve.
- Baseline's linear trend is fitted as VTD vs horizon_days over the monotone-adjusted reliable points.
- In a backtest, a user with `days_observed - k < 0` didn't exist yet and is dropped.
- Backtest truth uses only cells that are reliable *today*, so the truth itself is ≥500-supported.
- Extreme-value analysis (with/without top users) is a later spec. It will reuse `Evidence` and doesn't change this contract.

## Looked up

- No code exists yet. The repo holds only the README, the brief, the data docs and `.gitignore`. Remote: `rst0070/ltv-market-predict`.
- C: 15,338 users, 8 segments. Reliable horizons (FTD ≥ 500):

| Segment | Reliable horizons |
|---|---|
| aurora | D7–D180 |
| borealis | D7–D150 (D180 has 496) |
| cobalt | D7–D150 |
| dune | D7–D210 |
| ember, fjord, grove, harbor | none (harbor has 19 users) |

  So Baseline returns nothing for half the segments.
- Reference coverage:

| Segment | Reference curves |
|---|---|
| cobalt | A only |
| fjord | B only |
| grove | A only, and A's grove curve is entirely missing (can't fit) |
| borealis | B's curve entirely missing |
| aurora, dune, ember, harbor | A and B |

  The reference file also has `iris` and `juniper`, which are not in C. A/B `ftd_count` is null on extrapolated rows.
- The brief requires `days_observed >= n`, and immature users carry values in later columns (confirmed in the data dictionary).

Tell me what's wrong with the shape, or answer the three decisions. After that I'll expand it into the spec and post it as the GitHub issue.

### Me (2026-12-05T05:26:32)

open the issue first. I will read and review that

### Claude (2026-12-05T05:27:29)

I've opened the issue for you to review: https://github.com/rst0070/ltv-market-predict/issues/1

The same spec is saved locally at `docs/specs/core_contract.md` with `status: draft`. It isn't committed yet. The spec checker passes on it.

You asked for the issue before we'd agreed the design, so the three choices I listed earlier are in the issue's **Open questions** section, still open. The spec stays a draft until you answer them.

## Questions for you
1. **When an abstention counts as correct:** should the rule be fixed now or later? For now the scoring only marks a cell as abstained.
2. **What the scenario truth covers:** every cell not reliable today, or only cells with 500+ users after the generated fill? For harbor (19 users), the first option means its truth is almost entirely generated.
3. **What this spec leaves out:** the concrete scenario generators (whales, shape changes and so on) and the segment-assignment table. Confirm they belong in later specs.
4. Anything else in the **Assumed** list from my last message that you'd override.

## Decisions I made while writing it
- **Four PRs:** observed table → Evidence + contract + Baseline → fixtures → evaluator, each one building on the previous. Each has a line budget of 200–350.
- **`Never touch: data/**`:** the inputs are read-only.
- **Error names:** `ContractError` for a malformed curve, and `KnownCellModified` for a scenario fill that changes real data.
- **AC-2 uses real counts:** aurora has 6188 users at D7, 615 at D180 and 0 at D210, so the maturity filter is tested against the actual data.

## Behaviors → acceptance criteria
| B | AC |
|---|----|
| B-1 | AC-1, AC-2 |
| B-2 | AC-3 |
| B-3 | AC-4 |
| B-4 | AC-5, AC-6 |
| B-5 | AC-7 |
| B-6 | AC-8, AC-9 |
| B-7 | AC-10 |

Every behavior has a test case, and every test case comes from a behavior.

## Assumptions I haven't checked
- I'm reading "observed VTD" as the mean per user. The A/B reference values are on the same scale, but nothing states it explicitly.
- Baseline fits its linear trend on VTD against horizon days. The brief doesn't say what the trend is fitted against.

## Ready check
- ✓ Spec checker passes
- ✓ Shape section present, but you haven't agreed it yet
- ✓ Every test case has a Given/When/Then
- ✗ Open questions still has three unanswered items
- ✓ Out-of-scope line is there
- ✓ Verification plan has a runnable command (`uv run pytest -q`)
- ✓ The contract describes behaviour only, not how to implement it

Leave comments on the issue or reply here, and I'll update the file and the issue together.

### Me (2026-12-05T05:45:19)

few things need more details:
- the user data - we havent define the shape of expressing user
- difference between Evidence.observed vs Evidence.users explain more detail about this. the concept seems duplicated.
- about the `RELIABLE_FTD`, the value 500 is for baseline. we never decided to use it directly. so we need to make it clear in the code - it is used for baseline not rule for our new logic

### Claude (2026-12-05T05:45:57)

I've redrawn only the parts that change, one per point. The issue isn't updated yet. I'll do that once you agree.

## 1. How a user is represented: `Cohort`

The source table has a trap: immature users carry values in later columns. My proposal is to remove that trap where the data is loaded, so nothing after that point has to remember the maturity rule.

```diff
+ Cohort  (a validated frame, one row per user)
+   user_id: str, segment: str, days_observed: int >= 0
+   vtd_d7 … vtd_d360: float | NA
+   invariant: vtd_dN is NA  ⇔  days_observed < N
+   (load masks immature cells to NA. A mature cell that is null in the source is an error.)
+
+ FilledCohort  (same columns, no NA anywhere)
+   = a Cohort plus a generated future for its NA cells. Only scenario fixtures create one.
```

What this gives us:
- **Maturity becomes a property of the data.** It's enforced once, at the load boundary, and tested once. NA means "not observed yet", and no code needs to check `days_observed`.
- **The scenario "unknown cells" are exactly the NA cells.** The guard check becomes simple: every non-NA cell in the Cohort is unchanged in the FilledCohort.
- **A backtest is a Cohort with `days_observed - k`, masked again.**

The alternative is a long table (`user_id, segment, days_observed, horizon, vtd`) holding only matured cells. It's equally safe, but it's further from the source and makes per-user curves awkward to work with. I recommend the wide, masked shape.

## 2. `Evidence.users` vs `Evidence.observed`

You're right, they overlap. `observed` holds no information that `users` doesn't. It's only a summary (count and mean per segment × horizon), so I'll make it derived instead of stored:

```diff
  Evidence (frozen)
-   users, observed, reference
+   cohort: Cohort           # the facts, per user
+   reference: DataFrame     # A/B curves
+   observed -> ObservedTable   # read-only property = summarize(cohort), computed once and cached
```

| | `cohort` | `observed` |
|---|---|---|
| Grain | user | segment × horizon |
| Holds | each user's VTD at each matured horizon | `ftd_count`, `vtd_mean` |
| Who needs it | strategies that look at the distribution: whales, trimmed mean, the top-users comparison from brief item 5 | every strategy: the curve itself |
| State | stored | derived, so it can't disagree with `cohort` |

The observed table stays because every strategy needs the same count and mean, and README §1 says that calculation is written once and tested heavily. Strategies read it and don't re-aggregate.

## 3. The 500 threshold belongs to Baseline

The observed table becomes plain facts, with no `reliable` column. The threshold moves to where it's actually a choice:

```diff
- horizons.py: RELIABLE_FTD = 500
- ObservedTable.reliable
+ Baseline(min_ftd: int = 500)   # the production threshold, a Baseline parameter
+                                 # other strategies decide their own support rule, if they need one
```

This has a knock-on effect on the fixtures. They also used "reliable" to decide which cells are hidden. I'd separate the two questions:

```diff
  Fixture.truth
-   backtest: cells reliable today and not reliable after the shift
-   scenario: cells not reliable today
+   backtest: every cell whose truth is well supported today (ftd_count >= truth_min_ftd)
+   scenario: every cell (the filled future is complete)
+ ScoreTable gains known_ftd_count = ftd_count at that cell in the strategy's input
```

- `truth_min_ftd` is a **truth-quality** setting on the backtest builder. It says nothing about how a strategy should behave. I default it to 500 so it matches production. That's an assumption, so override it if you want.
- Scoring isn't tied to any threshold any more. Results can be split later by `known_ftd_count`, for example into "error where the input had fewer than 100 users". This also answers open question 2: scenario truth covers every cell, and filtering happens at analysis time.

## Behavior changes
- **B-1** The `Cohort` invariant: a cell is NA exactly when `days_observed < N`. The observed table counts and averages only non-NA cells.
- **B-2** (was "reliable ⇔ ≥500") The observed table only reports facts. Baseline uses its own `min_ftd`, which defaults to 500.
- **B-5 and B-6** Truth sets as above, and score rows carry `known_ftd_count`.

## Assumed (new)
- Source mature cells are never null. Load raises an error if one is. (Aurora has no nulls; I haven't checked the other segments.)
- `truth_min_ftd = 500` as the default for backtests.

If this looks right, I'll update the spec file and the issue together.

### Me (2026-12-05T05:53:18)

I agree about Cohort removes the trap (filled value without actual observation) - but it is clear in the data?

and for overall, i think you are trying to make "evidence" to hold it's own data processing logic. I will not go with that way. so i think we can just remove the "observed" things at all.
all the calculation required for logic is lying in strategy. not in evidence. that seems just additional cosmatic for now

### Claude (2026-12-05T05:53:45)

## Is the trap visible in the data?

No. I checked every cell in Market C:

| | cells | null |
|---|---|---|
| Mature (`days_observed >= N`) | all | 0 |
| Immature (`days_observed < N`) | 152,310 | **0** |

Every immature cell holds a value, and only `days_observed` tells the two kinds apart. The values also look believable. Take users between D30 and D60: 96% have a `vtd_d60` equal to their `vtd_d30`, 3% show a higher value and 1% a lower one. If you computed a column mean naively, you'd get a smooth, wrong curve with no error. So the trap is real and invisible, and masking it at load is worth doing. It also gives a simple guard: after loading, `NA ⇔ days_observed < N`.

## Evidence holds data, and strategies do all the calculation

Agreed. The observed table is removed.

```diff
  Evidence (frozen)
-   cohort, reference, observed (derived property)
+   cohort: Cohort          # masked user-level C
+   reference: DataFrame    # A/B curves as supplied
+   (no methods, no derived views)

- observed.py / ObservedTable
  Baseline(min_ftd: int = 500)
+   computes its own per-cell count and mean from the cohort
```

The only calculation outside a strategy is in evaluation: fixtures compute a **truth** mean per cell, and the evaluator records `known_ftd_count`. That measures the strategy; it isn't estimation logic. Whether two strategies share a helper later is up to whoever implements them; the spec doesn't fix it.

Your README's "Shared preparation" section no longer matches this. I'd rewrite it in the same update: the single heavily tested step becomes the **Cohort load (masking)**, not an aggregated table.

## Behaviors (renumbered)

- **B-1** Loading produces a `Cohort`. `vtd_dN` is NA exactly when `days_observed < N`, mature values come through unchanged, and a null mature cell raises an error.
- **B-2** Every strategy output passes `check_curve`: 17 horizons in order, `None` exactly when the source is `unavailable`, every reason non-empty, no NaN.
- **B-3** Baseline uses its own `min_ftd` (500 by default) and follows the production method end to end, starting from the cohort.
- **B-4** A backtest moves the snapshot back by k days and masks again. Truth is today's mean at cells with `ftd_count >= truth_min_ftd`.
- **B-5** A scenario fills only NA cells, and a fill that touches a non-NA cell raises an error. Truth is the mean over all filled users, at every cell.
- **B-6** `evaluate` returns one row per truth cell. Each row carries `known_ftd_count`, and abstentions are recorded as abstentions.

## PR plan change
PR 1 becomes **setup + Cohort load**: masking, the null check, and a test against real counts (aurora has 6,188 non-NA cells at D7, 615 at D180 and 0 at D210). PRs 2–4 stay as they were.

## Assumed (still open)
- `truth_min_ftd = 500` as the backtest default.
- The open questions in the issue still stand, except that scenario truth now covers every cell.

If you're happy with this, I'll update the spec file, the issue and the README section in one go.

### Me (2026-12-05T05:55:14)

okay go ahead to update

### Claude (2026-12-05T05:55:58)

Now the README section:

### Claude (2026-12-05T05:56:21)

I've updated the issue with the revised spec, and it's renamed to "Cohort, strategy contract, fixtures, evaluator": https://github.com/rst0070/ltv-market-predict/issues/1

The local copy at `docs/specs/core_contract.md` matches it and passes the spec checker. I also updated `README.md` directly. Neither file is committed yet.

## What changed in the spec
- **Cohort:** this is now the one shared step. Loading the data marks every immature cell (`days_observed < N`) as NA. A missing value where the user is mature raises `SourceDataError`. The Decisions section records why: all 152,310 immature cells have a plausible-looking value.
- **Evidence:** it's just `cohort` + `reference`, with no methods and no observed table. Strategies do all the calculation.
- **500 threshold:** it's now Baseline's `min_ftd` setting, and there's no project-wide constant. A new test case, AC-7, checks that changing `min_ftd` changes Baseline's output.
- **Fixtures:**
  - Backtests have their own `truth_min_ftd` setting, 500 by default, which controls how much data a truth value needs. It has nothing to do with how strategies behave.
  - Scenario truth now covers every cell.
  - Each scored row records `known_ftd_count`, the number of users behind that cell in the strategy's input.
- **Behaviors:** renumbered to B-1 … B-6, with 11 test cases, at least one per behavior.

## README changes
- "Shared preparation" now describes the Cohort and says per-cell counts, means and thresholds belong to strategies.
- The strategy input line is now "Evidence (Cohort, reference)".
- The integrity-check list says "maturity mask" and "Baseline's 500 (`min_ftd`)".
- The layout line says "Cohort load" instead of "observed table".

## Questions for you
1. **When an abstention counts as correct:** decide the rule now, or wait until strategies exist?
2. **What this spec leaves out:** confirm that scenario generators and the segment-assignment table belong in later specs.
3. **Truth threshold:** `truth_min_ftd = 500` is my assumption, chosen only to match production. It's written into Decisions, so override it if you want something else.

The spec stays a draft until 1 and 2 are answered. Once they are, I'll mark it `ready`, and I can commit the spec and the README change on this branch if you'd like.

### Me (2026-12-05T06:00:36)

decisions for the questions:
1. explain the "abstention" what is shown by that
2. yes those are out of scope
3. thats right

other things:
- question - so all data is loaded onto Evidence? so the Cohort is not limited to one segment, it is whole market C data. right?

### Claude (2026-12-05T06:01:02)

I've applied your answers to questions 2 and 3 to the spec and the issue, and the spec checker still passes.

## Is Evidence the whole of Market C?

Yes. One `Evidence` object holds the whole market:
- **`cohort`**: every Market C user from all eight segments.
- **`reference`**: the whole A/B file, including `iris` and `juniper`, which have no Market C users.

The `segment` argument only says which curve to produce. It doesn't limit what the strategy can read, and that's deliberate:
- A strategy can borrow from other segments. For example, harbor has 19 users, so a strategy might use the shape of a larger segment for it. When it does, its `reason` has to say so.
- Fixtures move back or fill the whole market at once, so every segment's curve is scored against the same snapshot.

The spec now states this in the Contract and records it in Decisions.

## What an abstention is, and what it shows

An abstention is a cell where the strategy returns `value=None` with a reason, but the fixture does have a truth value. The score row gets `outcome = abstained`, and its error columns are empty (NA).

**What it shows: coverage.** For each strategy you can count how many truth cells it filled and how many it left blank, and break that down by segment, horizon or `known_ftd_count`. Together with the error on the filled cells, that gives a pair such as "fills 70% of cells with a median error of 8%".

**What it can't show on its own: whether leaving a cell blank was right.** "Correct abstention" means "a value here would have been badly wrong". A blank cell has no value to compare with the truth, so judging it needs a stand-in guess and an error limit. One example rule: "abstaining is correct if Baseline's value, or the reference value, misses the truth by more than X%". That rule is a judgement call, not a fact.

## My recommendation for question 1

Leave the rule out of this spec. The evaluator records `valued` / `abstained` together with the error and `known_ftd_count`. That's enough to compare any strategy with Baseline on coverage and accuracy, cell by cell.

Define "correct abstention" once a second strategy exists. At that point you'll have real cells where two strategies disagree, and the X% limit can be chosen by looking at them rather than guessed now.

If you agree, I'll close the question, add this as a Decision and mark the spec `ready`. I can also commit the spec and the README change on this branch.

### Me (2026-12-05T06:02:57)

agree. lets leave the abstention scoring.
update the issue. i will review one more time

### Claude (2026-12-05T06:03:10)

The issue is updated and ready for your review: https://github.com/rst0070/ltv-market-predict/issues/1

**What changed:**
- **Abstention:** the open question is gone. A new line in Decisions records that the spec has no scoring rule for "correct abstention". The rule waits until there's a second strategy to compare against Baseline.
- **Open questions:** the section now reads `None`.
- **Status:** I changed it from `draft` to `ready` in the spec's header (first lines of the issue body), because every item in the ready check below passes. If your review turns something up, I'll set it back to `draft`.

**Ready check**
- ✓ The spec checker passes.
- ✓ The design section matches what we agreed: Cohort masking at load, Evidence holding only the cohort and reference curves for the whole market, 500 as Baseline's `min_ftd`, and the fixture truth rules.
- ✓ Each of the 11 acceptance criteria tests one behaviour, written as Given/When/Then.
- ✓ Open questions is empty.
- ✓ There is an explicit out-of-scope line: scenario generators, the segment-assignment table, extreme-value analysis, other strategies, the notebook, the summary and the AI logs.
- ✓ The verification plan names a command you can run: `uv run pytest -q`.
- ✓ The contract describes what each part must do, not how to build it.

The spec file at `docs/specs/core_contract.md` and the README edits are still uncommitted on `docs/readme-structure`. Tell me after your review if you want them committed.

### Me (2026-12-05T06:11:25)

one small thing to discuss - `FilledCohort` 
is it just only for expressing fixture data?

then i think we dont need it? fixture data is following same contract to show the data, and evaluation code already knows that separation - based on real data, strategy expects fixture data while the two different data shares same contract

### Claude (2026-12-05T06:11:40)

You're right. `FilledCohort` was only the output of the scenario fill, used inside `scenario_fixture` to compute truth, and it never reached a strategy or the evaluator. So I've removed it from the spec and updated the issue: https://github.com/rst0070/ltv-market-predict/issues/1

**What a strategy sees:** only a `Cohort`, as `Evidence.cohort`, whether the data is real today, a backtest, or a scenario.

**Where the filled data lives:** it is now described only as the fill's return value in the `scenario_fixture` builder: the same rows and columns, with every NA cell filled. It is turned into `Fixture.truth` and goes no further.

**One distinction I kept on purpose:** the filled data doesn't satisfy the Cohort rule, because cells where `days_observed < N` now have values. That's why it is described as a plain return value rather than a Cohort. Keeping that rule strict means it means the same thing wherever a Cohort appears.

I added a line to Decisions recording this. The spec still passes the spec checker and is still marked `ready`.

### Me (2026-12-05T06:13:14)

now one more check about the scope of this spec.
in scope is making contract, and structure. not making any actual logic, or fixture data, or fixture generator.
is it right?

### Claude (2026-12-05T06:13:27)

Not quite. The current spec does more than that: it also builds Baseline and the backtest builder, which are real logic and a fixture generator. Here's how everything in it falls against your definition:

| Item in the spec | Kind | Under "contract and structure only" |
|---|---|---|
| `HorizonEstimate`, `Curve`, `Strategy` ABC, `check_curve`, `ContractError` | contract | in |
| `Evidence`, `Fixture`, `ScoreTable` types | contract | in |
| `Cohort` type and its rule (NA ⇔ `days_observed < N`) | contract | in |
| `load_cohort` (masks immature cells at load, raises `SourceDataError`) | enforces the Cohort contract on real data | **your call** |
| `scenario_fixture(fill)` (checks the fill, turns its output into truth) | harness, not a generator | **your call** |
| `evaluate` (runs strategy × fixtures and builds the score table) | harness | **your call** |
| `Baseline` (PR 2, AC-5..7) | estimation logic | out |
| `backtest_fixture(k)` (PR 3, AC-8) | fixture generator | out |

## Two possible scopes

**A. Contract only.** The spec defines types, the ABC and `check_curve`. Everything else becomes its own spec. Tests use a small hand-made Cohort and a stub strategy.

**B. Contract + harness (my recommendation).** The spec covers the contracts plus `load_cohort`, `scenario_fixture` and `evaluate`, and leaves out Baseline and every fixture generator. Why I'd include those three:
- They're what make the contract **checkable**. Without `load_cohort` the Cohort rule is never applied to real data, and without `scenario_fixture` the "known cells untouched" guard from your README has no home.
- They don't depend on any judgement about how to estimate, so they're as fixed as the types.
- They can be tested with a stub strategy and a stub fill, so no real logic is needed.

Under B the PR plan would shrink to:
1. Setup + Cohort type + `load_cohort` (AC-1..3)
2. Evidence + strategy contract + `check_curve` (AC-4)
3. Fixture type + `scenario_fixture` guard (AC-9, AC-10)
4. `evaluate`, tested with a stub strategy (AC-11)

Baseline (AC-5..7) and `backtest_fixture` (AC-8) would move to a follow-up spec, which is where the Baseline vs backtest comparison would also go.

Which do you want, A or B? I'll rewrite the spec, set it back to `draft` until you've reviewed it, and update the issue.

### Me (2026-12-05T06:14:42)

B, go ahead and update the issue

### Claude (2026-12-05T06:15:35)

The issue is rewritten to option B and set back to `draft` for your review: https://github.com/rst0070/ltv-market-predict/issues/1

**What the spec now covers:**
- **Contracts:** `Cohort`, `Evidence`, `HorizonEstimate`/`Curve`, the `Strategy` base class, `check_curve`, `Fixture` and `ScoreTable`.
- **Harness:** `load_cohort` (blanks out immature cells at load), `scenario_fixture` (checks that a fill leaves real cells alone, then computes truth) and `evaluate`.
- **No concrete strategy in `src/`.** The tests use a stub strategy and a stub fill kept in `tests/stubs.py`.

**What moved out:**
- Baseline and `backtest_fixture`, with their test cases, are now a separate follow-up spec.
- What we already agreed for them is kept in a "Carried to the follow-up spec" line under Decisions, so it isn't lost:
  - Baseline's `min_ftd=500` setting.
  - The backtest's `k` shift and re-masking.
  - `truth_min_ftd=500`.
  - The way Baseline's trend is fitted.

**Smaller changes:**
- There are now 4 behaviors and 8 test cases, numbered from 1 again. I added one test case: `evaluate` must fail when a strategy returns a malformed curve.
- There are 4 PRs, each with a budget of 150–200 lines.
- The manual QA check now loads the real data and compares the matured-user counts per segment, for example aurora 6188 / 615 / 0 and harbor 19 / 9 / 5. It no longer runs Baseline.
- The spec still passes the spec checker and has no open questions. Tell me after your review and I'll mark it `ready` again.

The spec file and the README edits are still uncommitted on `docs/readme-structure`.

### Me (2026-12-05T06:16:47)

now the spec is ready.
commit the spec, and open PR from current branch

### Claude (2026-12-05T06:17:07)

I've committed the spec and opened the PR: https://github.com/rst0070/ltv-market-predict/pull/2

- **Commit `5d99e16`** on `docs/readme-structure` (pushed) has:
  - `docs/specs/core_contract.md`, with its status changed to `ready`.
  - The README changes that make it describe the Cohort design.
- **Issue #1:** its body is synced to the `ready` version. The PR only links it with "Refs #1" rather than "Closes", so the issue stays open to track the implementation.
- **PR #2 targets `main`.** The spec needs to be merged before implementation PR 1 (setup and Cohort load) starts, because each implementation PR is checked against the spec at its base. The PR also contains the earlier README commit (`630c371`), since that commit isn't on `main` yet.
