## Session 6: 2026-12-05T07:13 UTC (ac9c509f)

### Me (2026-12-05T07:13:17)

after finishing @docs/specs/core_contract.md , we will start to make the scenario data - per scenario fixture.

deeply investigate and investigate the data too @data/ 

in this session, we will shape some structure for the fixture.

what im thinking about is
1. figure out the traps in the data
2. define "data generation logic" for each trap patterns
3. so make it applicable for each segement estimation

lets discuss about this

### Claude (2026-12-05T07:13:19)

I'll start by reading the data docs and the current code, then profile the data.

### Claude (2026-12-05T07:13:22)

Now a profiling pass over the data.

### Claude (2026-12-05T07:15:22)

# Traps in the Market C data and a proposed structure for scenario fixtures

I loaded the masked cohort and the reference and profiled both. Below are the traps I found, with evidence, followed by a proposed structure for the fixtures and the decisions we need to make.

## 1. Traps in the data

| # | Trap | Evidence | Segments hit | What a naive strategy gets wrong |
|---|---|---|---|---|
| T1 | **Values in immature cells** | 152,310 immature cells all hold values; 93% equal the user's last observed value | all | Produces a smooth plateau curve. **The `load_cohort` mask already closes this.** |
| T2 | **Users thin out at late horizons** | aurora has 6188 users at D7, 615 at D180 and 0 at D210. borealis D240 uses only 69 users and its mean is **210** (it was −26 at D180) | aurora, borealis, cobalt, ember, fjord | The last horizons are based on the earliest few users and are very noisy. A linear fit through them follows the noise. |
| T3 | **Whales, both positive and negative** | One borealis user drops to −27.6k at D60, and the segment mean goes negative from D60 onward. One cobalt user ends at −29k, which makes the D150 mean −37.8. One aurora user reaches +19.5k. Removing the top 1 or top 3 users changes most late means by 30–100% | borealis, cobalt, aurora, dune, fjord | A whale's weight is 1/n, and n shrinks with horizon, so the same user moves the mean more at each later horizon. This **breaks monotonicity** even though the whale's own path is steady. |
| T4 | **All growth comes from the tail** | The median user is flat at about 4.7 from D30 onward in every segment. About 10–25% of users ever grow after D30 | all | A mean curve's "trend" is a tail effect, so its variance is far larger than the n suggests. |
| T5 | **Paths go down, and negatives are valid** | 10–32% of users have a cumulative value that decreases at some point. harbor's mean is negative at every horizon (−71 from D240) | harbor, everyone a little | Forcing monotonicity or clipping at 0 hides real losses. |
| T6 | **Recent users differ from early users** | borealis D30 trimmed mean is 6.3 for early users (≥120 days) and 3.6 for recent ones; the median is 4.6 vs 2.4. dune's 57 recent users have a trimmed D30 mean of −18 | borealis, dune, fjord | Late horizons are measured only on early users. If recent users are worse, the late curve is biased upward. |
| T7 | **Gaps in the acquisition timeline** | aurora's oldest user is 200 days. dune has 116 users at ≥360 days but only 4 in the 270–299 day bucket. harbor has 19 users scattered across 0–411 days | aurora, dune, harbor | "Reaches D360" can mean "5 users". |
| T8 | **Segments that never reach 500** | grove 70, harbor 19, fjord 350, ember 393. ember drops from 380 users at D60 to 48 at D150 | grove, harbor, fjord, ember | Under the production rule these segments have **no supported point**, so production logic leaves them empty or falls back to the reference. |
| T9 | **A and B disagree** | aurora D360 is 32 in A and **171** in B. harbor is 310 in A and 132 in B. C's own D30 level (aurora 5.8) is between A (4.0) and B (11.5) | aurora, harbor, ember, dune | "Use the reference" isn't one choice. Which market, and in level or in shape? |
| T10 | **Reference reliability** | A harbor, A grove and B borealis are labelled `observed` with FTD < 500. A cobalt is extrapolated from D90 onward (exact +2.9 per 30 days). Coverage is missing for fjord in A, cobalt in B and grove in B. iris and juniper exist only in the reference | cobalt, grove, harbor, fjord, borealis | The `value_type` label alone can't be trusted; `ftd_count` has to be checked. |
| T11 | **C's curve shape differs from the reference shape** | C's trimmed D90/D30 is 1.2–1.8. In A/B it is 1.6–3.5 | most | Taking the reference's growth multipliers overstates C. |

## 2. Two findings that drive the fixture design

**(a) Past C's frontier there is no truth, only assumptions.** Each segment's frontier is the last horizon with any mature users: aurora D180, borealis and cobalt D240, ember D150, fjord and grove D120, dune and harbor D360 (on 116 and 5 users). Whatever the fill writes beyond that point is an assumption about the future. If a fill follows A's shape, any strategy that uses A wins by construction.

So a single scenario proves nothing. **Scenarios should come in families of assumptions that contradict each other** (plateau, A shape, B shape, C's own trend), and a strategy is judged by how it does across the family. The follow-up backtest spec measures how realistic a strategy is; these scenarios measure how robust it is.

**(b) Some traps are in the known data, not in the future.** T2, T3, T6, T8 and T10 concern what the strategy *sees*. A fill can only write the future. The good news is that `scenario_fixture(cohort, reference, fill, id)` already accepts any valid Cohort and any reference. So a trap can transform the known side first, and the contract doesn't change.

## 3. Proposed structure

```mermaid
flowchart LR
  C["real Cohort + reference"] --> KT["known transform<br/>(inject whale, thin out,<br/>shift recent users, drop/corrupt ref)"]
  KT --> SF["scenario_fixture(cohort', ref', fill)"]
  F["fill = continuation engine<br/>+ tail assumption"] --> SF
  SF --> FX["Fixture<br/>id = trap/segment/assumption/seed"]
```

```python
# a trap = what it does to the known side + what it assumes about the future
@dataclass(frozen=True)
class Trap:
    id: str                                   # "whale_exit", "ref_disagree", ...
    transform: Callable[[Cohort, DataFrame, str, Generator], tuple[Cohort, DataFrame]]
    fill: Callable[[str, Generator], Fill]    # (target segment, rng) -> fill

def build(trap, cohort, reference, segment, assumption, seed) -> Fixture
# one fixture per (trap x target segment x tail assumption x seed);
# untouched segments get the neutral fill and act as controls
```

**Continuation engine (shared by every fill).** For an immature user whose last observed horizon is h, it adds the increments from h onward of a randomly chosen mature *donor* from the same segment. Donor increments keep T4 and T5 intact: the fill is lumpy, has a heavy tail and can go down. Past the segment's frontier there are no donors, so the **tail assumption** takes over: `plateau | a_shape | b_shape | c_linear | pooled_dune`. dune is the only C segment with real D360 users. Everything is seeded, so fixtures are deterministic.

**Traps mapped to generators:**

| Trap | Known transform | Fill |
|---|---|---|
| T2 + T3 whale at a thin horizon | Move one ±whale into the oldest users of the target segment | neutral |
| T3 whale removed | Remove the real whale from known; truth puts it back with its population weight | neutral |
| T6 recent users differ | none | Fill recent users with donors scaled by k (0.5, 1, 1.5) |
| T8 sparse segment | Subsample the target segment down to 20 / 70 / 350 users | neutral |
| T9 + T11 reference disagreement | none | Tail assumption family {A, B, C-linear, plateau} |
| T10 unreliable reference | Drop the target's reference rows, or relabel low-FTD rows | neutral |

**Applying traps to each segment:** each trap takes `segment` as a parameter, so the same generator runs for all 8 segments. A trap only runs where its precondition holds. For example, "whale at a thin horizon" needs a horizon with fewer than 100 users, and "reference disagreement" needs both A and B. The score table already has `segment` and `known_ftd_count` columns, so results can be split by trap and by segment without changing the evaluator.

## 4. Decisions to make

1. **Known transforms:** do you accept that a scenario's `known` can be a modified cohort? It fits the current contract, but the spec says "the known part is the input cohort itself". That still holds, because the input is the transformed cohort, but it should be written down.
2. **Truth past the frontier:** are you happy with a family of tail assumptions, and with judging a strategy across the family (worst case or spread) rather than on one scenario? This would add a family-level aggregate on top of `ScoreTable`, either in this spec or later.
3. **Target scope:** apply the trap to one target segment and use the other 7 as controls (my recommendation, because it isolates cause and effect), or apply it to all segments at once?
4. **Donors:** same segment only, or pooled when a segment has too few donors (grove, harbor)? Pooling is itself an assumption.

My recommendation is yes to 1, yes to 2 with the aggregation left to a later spec, one target segment for 3, and for 4 same-segment donors with pooling as an explicit, named assumption.

Once we've settled these, I can turn this into a spec with `/wonbin:spec-discuss`.

### Me (2026-12-05T07:23:41)

"using existing data as-is" is the rule for fixture. we will not modify any of it.

and i said trap, but "trap" is actually not a right framing for this task.
its more like "ScenraioGenerator" - since we also need to cover general cases not only the trap cases

based on this reshape again

### Claude (2026-12-05T07:24:28)

# Scenario generators, reshaped around "existing data as-is"

The as-is rule simplifies things a lot, and it changes what a scenario fixture actually measures.

## What the rule implies

The known side is always the real cohort plus the real reference. A scenario generator decides one thing only: **what the hidden cells hold**, meaning the masked immature cells and everything past each segment's frontier. The `KnownCellModified` guard already enforces this.

**The consequence: a deterministic strategy returns the same curve on every scenario fixture, because its input never changes.** Scenario fixtures therefore don't test how a strategy reacts to different inputs. They test **how well one answer holds up across plausible futures**. Each fixture is one possible truth, and the score shows where the curve sits within that spread.

The traps from my last message become **properties of the input that every fixture shares**: thinning, whales, sparse segments, A/B disagreement and unreliable reference rows. They're always present, so there's no need to inject them. They still guide which futures are worth generating. The only way to vary the input is the follow-up backtest, which hides users by shifting the snapshot back. Values aren't modified there either; see question 4.

## Structure: a fill is built from three parts

The fill for a user's hidden cell at horizon n, where h is that user's last observed horizon:

```
hidden_value(user, n) =
  within the frontier:  Continuation  - how the user moves from h to n, using matured users of the same segment
  past the frontier:    Tail          - the shape beyond the last horizon C has evidence for
  (optional)            Modifier      - a change applied on top (recent users differ, a future whale appears)
```

| Part | Options | General or stress case |
|---|---|---|
| **Continuation** | `plateau` (keep last value) · `donor` (add the increments from h to n of a random matured same-segment user) | donor is the general case; plateau is a lower-bound-style case |
| **Tail** | `plateau` · `c_trend` (linear from C's own points) · `ref_shape(A)` · `ref_shape(B)` · `c_pooled` (the shape of dune, the only C segment with real D360 users) | the A/B/C family covers the general cases, and contradicting tails are the point |
| **Modifier** | `vintage(k)`: recent users' increments × k · `future_whale(rate, size)`: rare large increments, written only into hidden cells | stress |

A `ScenarioGenerator` is one named combination with its parameters. Run with a seed, it produces one Fixture.

```python
class ScenarioGenerator(ABC):
    name: str                                    # "donor+ref_shape(B)", "plateau", ...
    def applies_to(self, segment, cohort, reference) -> bool
    def fill_segment(self, users, cohort, reference, rng) -> DataFrame   # fills only NA cells of one segment

def generate(gen, cohort, reference, seed) -> Fixture
    # runs fill_segment for each applicable segment, then scenario_fixture(...)
    # truth only for segments where applies_to is True
```

## Which tails apply to each segment

The frontier is the last horizon where the segment has mature users. Continuation (`plateau` or `donor`) applies to every segment; the donor pool is thin for harbor (5 users) and grove (6). The `c_trend` and `c_pooled` tails also apply to every segment.

| segment | C frontier | `ref_shape(A)` | `ref_shape(B)` |
|---|---|---|---|
| aurora | 180 | ✓ | ✓ |
| borealis | 240 (69 users) | ✓ | ✗ (B ends at D40) |
| cobalt | 240 (58) | ✓ (extrapolated after D90) | ✗ |
| dune | 360 (116) | ✓ | ✓ |
| ember | 150 (48) | ✓ | ✓ |
| fjord | 120 (33) | ✗ | ✓ |
| grove | 120 (6) | ✗ (A ends at D120) | ✗ |
| harbor | 360 (5) | ✓ (A's observed rows have FTD < 500) | ✓ |

So "applicable to each segment" comes down to `applies_to`. A generator produces truth only where its assumption can be formed, and the score table can then be split by generator × segment.

## Decisions for you

1. **Truth only for applicable segments.** `scenario_fixture` currently writes truth for every segment, and the fill must fill every NA cell. I recommend adding a `segments` argument so truth covers only the applicable ones. The alternative is a plateau fallback for inapplicable segments, which would quietly mix a second assumption into the fixture.
2. **The source's own immature values as a scenario.** They are existing data, so a `source_extract` generator fits the as-is rule. It is about 93% plateau, and it needs `data.py` (the only reader of the parquet files) to also expose the unmasked frame. I recommend including it: it's cheap, and it's the one future that comes from the data itself.
3. **Donor rule near the frontier.** At harbor and grove the donor pool is 5–6 users, so the donor method copies those few paths, whales included. I suggest a minimum donor count, below which the Tail part takes over from that horizon.
4. **Backtest.** It shifts `days_observed` back and masks again. That hides observations without changing values, so I'd treat it as within the as-is rule. Do you agree?

### Me (2026-12-05T07:40:49)

the name "scenario fixture" was just example.
and i think the thing we are goign to make is just L67 @src/ltv/fixtures.py 

we can make package like `src/ltv/scenario` with the callable contract

### Claude (2026-12-05T07:41:28)

# The `ltv.scenario` package: fills behind the existing `fill` parameter

Agreed. What we're building is the `fill` argument at `src/ltv/fixtures.py:67`, `Callable[[Cohort], DataFrame]`. `scenario_fixture` and its guard stay exactly as they are, and the new package only produces fills.

## What the contract implies

1. **Fills receive only the cohort.** The reference and the seed have to be bound when a fill is constructed. So each fill is a small object built with parameters, and `__call__(cohort)` returns the filled frame. Calling the same object twice gives the same result.
2. **A fill must fill every NA cell in every segment**, because truth is computed for all segments. A fill can't skip a segment it has no assumption for. Each segment's assumption must be chosen explicitly, and an assumption that can't be formed (B shape for cobalt) raises when the fill is constructed. It never falls back silently.
3. **Truth is only a segment mean.** The known cells are fixed, so the only scored output of a fill is the sum of its hidden cells per (segment, horizon). Whether each user's path looks realistic doesn't affect any score. Per-user randomness, such as donors or future whales, matters only because it **spreads the truth across seeds**. So effort should go into the implied mean and the spread across seeds, not into making paths realistic.

## Package shape

```diff
+ src/ltv/scenario/
+   __init__.py       Scenario (ABC), public builders
+   base.py           Scenario: name, __call__(cohort) -> DataFrame; write_hidden() writes NA cells only
+   frontier.py       frontier(cohort, segment, min_users) -> last horizon C can speak for
+   continuation.py   SegmentPart: plateau, donor(min_donors)          up to the frontier
+   tail.py           SegmentPart: plateau, c_trend, ref_shape(reference, market), c_pooled   past the frontier
+   modifier.py       vintage(k), future_whale(rate, size)            on top of a part
+   compose.py        per_segment({segment: part}, seed) -> Scenario
+ tests/test_scenario_*.py
```

```python
class SegmentPart(ABC):                       # the assumption for one segment
    name: str
    def check(self, cohort, segment) -> None  # raises ScenarioNotApplicable (e.g. no B curve)
    def fill(self, users, cohort, rng) -> DataFrame   # that segment's rows, hidden cells filled

class Scenario(ABC):                           # this is the `fill` passed to scenario_fixture
    name: str                                  # used as the fixture id, e.g. "donor>ref_shape(A)#seed3"
    def __call__(self, cohort) -> DataFrame

# composition
part = Then(donor(min_donors=30), ref_shape(reference, "A"))  # continuation up to the frontier, then tail
s = per_segment({seg: part for seg in SEGMENTS} | {"segment_fjord": Then(donor(30), ref_shape(reference, "B"))}, seed=3)
fixture = scenario_fixture(cohort, reference, s, id=s.name)
```

Responsibilities are split as follows:

| Piece | Owns | Doesn't own |
|---|---|---|
| `scenario_fixture` (exists) | guard, truth, the Fixture | any assumption about the future |
| `Scenario` | the per-segment assignment, the seed, the name | how a segment is filled |
| `SegmentPart` | one assumption for one segment, and whether it applies | other segments, truth |
| `write_hidden` | writing only into NA cells, so a part can't break the guard by construction | |

## Contract tests that apply to every Scenario

These are generic over every scenario, so a new part gets them for free:
- passes `scenario_fixture`'s guard on the real cohort
- the same seed gives the same frame; a different seed changes only random parts
- every value is finite
- `check` raises for combinations that don't apply (B for cobalt and grove, A for fjord and grove past D120)

## Decisions for you

1. **Name and level of `Scenario`.** I suggest `Scenario` as the composed object and `SegmentPart` for one segment's assumption. "Generator" could also mean the family that produces many seeds and combinations. Do we need a family object (for example, `scenarios(cohort, reference) -> list[Scenario]` covering a default grid), or do we leave enumeration to the caller and notebook for now?
2. **The `source_extract` scenario** (the source's own immature values). Fills only see the masked cohort, so this needs a new `data.load_source()` that `data.py` exposes, which keeps `data.py` the only reader of the parquet files. Is that in or out?
3. **First slice.** I'd ship `base`, `frontier`, `continuation.plateau`, `tail.plateau`, `tail.ref_shape` and `compose` with the generic contract tests first. `donor`, `c_trend`, `c_pooled` and the modifiers would come in a second PR. Does that split work?

If you're happy with these, the next step is to write this up as `docs/specs/scenario_fills.md` with `/wonbin:spec-discuss`.

### Me (2026-12-05T07:44:16)

good.
/spec-discuss open github issue as spec. not local file yet

### Claude (2026-12-05T07:44:23)

Most of the facts are already established in this session. I'll check the few I haven't read yet: horizons, the stubs, dependencies and the GitHub repo.

### Claude (2026-12-05T07:45:35)

# Draft shape for the `ltv.scenario` fills

Here is the shape for review. It follows from what we agreed in chat. Below the behaviors I've listed what I assumed and the facts I relied on.

## Flow

```mermaid
flowchart LR
  C["load_cohort()"] --> SF["scenario_fixture(cohort, reference, fill, id)<br/>(exists, unchanged)"]
  R["load_reference()"] --> SF
  R --> P["SegmentPart(s)<br/>e.g. Then(plateau, ref_shape(reference, 'A'), min_users)"]
  P --> S["per_segment({segment: part}, seed) -> Scenario<br/>(NEW, the fill)"]
  S -- "fill" --> SF
  SF --> FX["Fixture (id = Scenario.name)"]
```

## Target shape

```diff
  src/ltv/fixtures.py        scenario_fixture(cohort, reference, fill: Callable[[Cohort], DataFrame], id)   unchanged
+ src/ltv/scenario/
+   __init__.py              public: Scenario, SegmentPart, ScenarioNotApplicable, per_segment, Then,
+                                    continuation.plateau, tail.plateau, tail.ref_shape
+   base.py                  Scenario (callable: cohort -> filled frame, .name), SegmentPart (ABC, .name),
+                            ScenarioNotApplicable(segment, reason)
+   frontier.py              frontier(cohort, segment, min_users) -> horizon | None
+   continuation.py          plateau()                       hidden cells at n <= frontier
+   tail.py                  plateau(), ref_shape(reference, market)   hidden cells at n > frontier
+   compose.py               Then(continuation, tail, min_users) -> SegmentPart
+                            per_segment({segment: SegmentPart}, seed) -> Scenario
+ tests/test_scenario_*.py   one generic contract test runs over every shipped scenario
```

The tail rule decides what the truth is past the frontier, so it's the one fork I need you to pick:

```
(a) ratio of the segment mean, added to each user     <- recommended
    step n:  v_user(n) = v_user(prev) + M_F * (ref(n) - ref(prev)) / ref(F)
    M_F = segment mean at F after continuation
    => if no user is observed past F:  truth(n) = truth(F) * ref(n) / ref(F)
    whales are not amplified. Not applicable when M_F <= 0 or ref(F) <= 0

(b) the reference's absolute increments
    step n:  v_user(n) = v_user(prev) + (ref(n) - ref(prev))
    => truth(n) = truth(F) + ref(n) - ref(F)
    no sign problems, but ignores C's level (B aurora's increments are about 2x C's level)
```

## Behaviors

- **B-1** Every Scenario works as a `fill`. On the real cohort it passes `scenario_fixture`'s guard (writes only NA cells, all finite), and the same instance on the same cohort returns an identical frame.
- **B-2** `per_segment` needs exactly one part per segment in the cohort. A missing or unknown segment raises `ScenarioNotApplicable` naming the segment, and no frame is returned. `Scenario.name` encodes every part, its parameters and the seed, so two different configurations never share a name.
- **B-3** The frontier is the last horizon where at least `min_users` users of the segment have `days_observed ≥ n`. `Then` fills NA cells at `n ≤ frontier` with the continuation and NA cells at `n > frontier` with the tail. If the segment has no frontier, it raises `ScenarioNotApplicable`.
- **B-4** `continuation.plateau`: a hidden cell takes the user's last observed value, or 0 if the user has none (`days_observed < 7`).
- **B-5** `tail.plateau`: a hidden cell past the frontier takes the user's value at the previous horizon, so the segment is flat past the frontier.
- **B-6** `tail.ref_shape(reference, market)` follows rule (a) above. It raises `ScenarioNotApplicable` when the market has no value for the segment at the frontier or any later horizon, or when the reference value at the frontier or `M_F` is ≤ 0.

## Decide (you)

1. **Tail rule:** (a) or (b) above.
2. **`source_extract` scenario** (the source's own immature values, via a new `data.load_source()`): in this spec, or later?
3. **This spec covers PR 1 (base, frontier, both plateaus, composition, generic contract test) and PR 2 (`ref_shape`).** `donor`, `c_trend`, `c_pooled`, `vintage` and `future_whale` would go to a follow-up spec, because each needs its own assumption choices (donor matching, the trend fit). Is that right?

## Assumed

- Names: `Scenario` for the fill and `SegmentPart` for one segment's assumption. There is no family or grid object; the caller or notebook enumerates scenarios.
- `min_users` is a required argument of `Then`, with no default, so every frontier is an explicit choice.
- Applicability is checked when the scenario is called, because the frontier and `M_F` need the cohort. It is not checked at construction.
- The reference is used as-is, including `extrapolated` rows and `observed` rows with FTD < 500. Reliability is part of the scenario's name and assumption, not something it filters out.
- A user with no observed value starts from 0.
- The `seed` exists in the contract now, but PR 1 and PR 2 parts are deterministic and ignore it.
- `scenario_fixture`, `data.py` and the evaluator are unchanged. Issue #9 (the guard missing `pd.NA`) stays out of scope.
- The spec id is `scenario_fills`, and it is published as a GitHub issue titled "Spec: scenario fills (ltv.scenario)", following the pattern of #1 and #13.

## Looked up

- `fill: Callable[[pd.DataFrame], pd.DataFrame]` at `src/ltv/fixtures.py:67`. The guard raises on modified, unfilled or non-finite cells and on any shape change. Truth is the mean over all users at every (segment, horizon).
- The core contract is merged to `main` (#8). The only dependencies are pandas and pyarrow; numpy comes with pandas, and scipy isn't installed.
- The existing stub fills are in `tests/stubs.py`.
- Reference values from D120 onward are all > 0 where present. A has no fjord, B has no cobalt or grove, A's grove ends at D120, and B's borealis ends at D40.
- Users with `days_observed < 7`: 39 in aurora and 307 in borealis, among others.
- Frontier examples at `min_users = 30`: aurora D180, borealis D240, ember D150, fjord D120, grove D60. harbor never reaches 30 users, so it has no frontier.

Once you've picked the tail rule and settled 2 and 3, I'll write the spec and post it as the issue.

### Me (2026-12-05T07:47:43)

decisions:
1. (a)
2. later
3. yes thats right

### Claude (2026-12-05T07:48:14)

Decisions recorded. Before writing the ACs, I'll check what the real data actually does under rule (a), because a segment whose mean is ≤ 0 at the frontier makes `ref_shape` not applicable.

### Claude (2026-12-05T07:49:30)

The lint passes. Next I'll post the spec as the GitHub issue.

### Claude (2026-12-05T07:49:44)

I posted the spec as issue **https://github.com/rst0070/ltv-market-predict/issues/15** (status: draft). As you asked, it's not in the repo yet; the local copy is at `/private/tmp/claude-501/s/894748724988/scratchpad/scenario_fills.md`. `spec-to-code` reads the spec from the base branch, so it needs to be committed as `docs/specs/scenario_fills.md` before PR 1 starts.

## Decide (you)
1. **AC-9 pins real-data results.** Under plateau continuation, the segment mean at the frontier is ≤ 0 for cobalt (−9.0), grove (−0.4) and harbor (−8.8). So `ref_shape` is **not applicable** for those three, and they can only get a plateau tail for now. Is it acceptable that these segments have no reference-shaped scenario until the follow-up spec adds `donor` or `c_trend`?
2. **The guard isn't touched.** `src/ltv/fixtures.py` is in Never touch, so issue #9 (`pd.NA`) stays open and separate.

## Decided without you
- **Error vocabulary:** `ScenarioNotApplicable(.segment, .reason)` with a `Reason` StrEnum (`missing_part`, `unknown_segment`, `no_frontier`, `no_reference`, `nonpositive_reference`, `nonpositive_mean`). This matches the `Rule`/`Change` pattern already in the code.
- **Order of `ref_shape` checks:** `no_reference`, then `nonpositive_reference`, then `nonpositive_mean`. A fixed order keeps AC-9's grove case unambiguous, because grove fails both the reference check and the mean check.
- **`Continuation` and `Tail` are separate ABCs** that `Then` composes. Those are the seams the follow-up parts (donor, c_trend) will plug into.
- **`Scenario.name` format is left to the implementer.** Only determinism and uniqueness are tested, because nothing reads the format.
- **Budgets:** PR 1 is 350 lines (6 modules plus the generic contract test). PR 2 is 250 lines.
- **Never touch** covers `data/**` and every existing `src/ltv/*.py` module. The package only adds files.

## Shape → AC
| B | AC |
|---|----|
| B-1 | AC-1 |
| B-2 | AC-2, AC-3 |
| B-3 | AC-4 |
| B-4 | AC-5 |
| B-5 | AC-6 |
| B-6 | AC-7, AC-8, AC-9 |

AC-9 also exercises B-1 on real data, but it is tagged B-6 because the parser accepts one behavior per AC. No behavior is without an AC, and no AC is without a behavior.

## Not confirmed in code
- AC-9's real-data numbers (frontiers, M_F values, reference coverage) come from a one-off script I ran in this session, not from any test.
- I haven't checked that `numpy.random.Generator` is a stable choice for the `seed` contract. No random part ships in this spec, so nothing here depends on it yet.

## Ready check
- ✓ `spec_parse.py` exits 0
- ✓ Shape section matches what you agreed, with tail rule (a)
- ✓ Every AC is Given/When/Then and observable
- ✓ Open questions: None
- ✓ Out of scope is explicit
- ✓ Verification plan has a runnable `uv run` command
- ✓ Contract states meaning only, with no mechanism

Every check passes. I've left it as `draft` until you've reviewed the two items above. Once you have, I'll flip it to `ready` and commit it as `docs/specs/scenario_fills.md`.

### Me (2026-12-05T08:10:22)



<pasted_content id="a44e">
explain why we need frontier.py , continuation.py, tail.py, and         
  compose.py                                                              
                                                                          
  the shape im thinking about is like just having base.py that fix the    
  contract, and add one python module per scenario generation function.   
  and each module will be the place only holding that case specific       
  logic.                                                                  
                                                                          
  i think its just simple code. why we need those? 
</pasted_content id="a44e">


### Claude (2026-12-05T08:10:45)

# Why I split it into four modules, and why your shape is better for now

You're right. Here is why I split it, and why most of those reasons don't hold up yet.

## Why I split it

| Module | Reason I had | Does it hold now? |
|---|---|---|
| `continuation.py` / `tail.py` | Avoid N×M modules once there are several continuations (plateau, donor) and several tails (plateau, ref_shape, c_trend) | **No.** Today there's one continuation. I designed for parts the spec explicitly leaves out. |
| `compose.py` (`Then`) | Glue for the continuation × tail split | **No.** It exists only because of that split. |
| `frontier.py` | Shared by every tail | **No.** Only `ref_shape` needs it. A plateau-then-plateau scenario is just "carry the last value forward", so it needs no frontier at all. |
| `compose.py` (`per_segment`) | One explicit assumption per segment, with no silent fallback | **Yes**, but it's contract, so it belongs in `base.py`. |

The split was speculative generality. Under your shape, the logic each module actually has is small: plateau is a forward-fill, and ref_shape is a frontier plus one formula.

## Your shape, applied

```diff
+ src/ltv/scenario/
+   base.py        the contract: SegmentFill (ABC: name, fill(users, rng)), Scenario,
+                  per_segment(fills, seed) -> Scenario, ScenarioNotApplicable, Reason
+   plateau.py     Plateau()                              each user keeps their last value (0 if none)
+   ref_shape.py   RefShape(reference, market, min_users) plateau up to the frontier, then rule (a)
```

- `base.py` holds only what every generator shares: the ABC, per-segment assembly (missing or unknown segment errors, naming, seed), and the error vocabulary.
- Each generator module holds its own case-specific logic and nothing else. The frontier lives in `ref_shape.py` and moves to `base.py` only when a second generator needs it.
- The cost shows up later, when `donor` arrives and we want "donor up to the frontier, then ref_shape". We can decide then whether that's a parameter (`RefShape(..., inside=Donor())`) or its own module. Nothing needs to be built for it now.

## What changes in the spec

- **B-3, B-4, B-5** become two behaviors:
  - **Plateau:** every hidden cell gets the user's last observed value, or 0 if the user has none.
  - **RefShape:** a hidden cell at or before the frontier gets the user's last observed value, and past the frontier it follows rule (a). A segment with no frontier raises `no_frontier`.
- **AC-4**, the stub continuation/tail test, goes away. Its frontier check moves into a RefShape AC.
- **PR 1:** `base.py` + `plateau.py` + the generic contract test, about 200 lines. **PR 2:** `ref_shape.py`, about 200 lines.
- **Out of scope:** `donor` and the other generators remain each a future module of their own.

If this is right, I'll rewrite the shape and ACs and update issue #15.

### Me (2026-12-05T08:11:03)

yes, rewrite and update issue #15

### Claude (2026-12-05T08:12:09)

I rewrote the spec to your layout and replaced the body of issue **https://github.com/rst0070/ltv-market-predict/issues/15** with it. It's still `draft`. The lint passes, and my local copy is at `/private/tmp/claude-501/s/894748724988/scratchpad/scenario_fills.md`.

## What changed
- **Layout:** `base.py` holds the contract: `SegmentFill`, `Scenario`, `per_segment`, `ScenarioNotApplicable` and `Reason`. There is one module per generator: `plateau.py` and `ref_shape.py`. `frontier.py`, `continuation.py`, `tail.py` and `compose.py` are gone.
- **Frontier:** it now lives inside `ref_shape.py`. It moves to `base.py` only when a second generator needs it.
- **Behaviors:** now B-1 to B-5. Plateau is one behavior (last value, or 0). RefShape is two: the frontier plus rule (a), then the not-applicable checks.
- **ACs:** now 8. The stub continuation/tail test is gone, and the frontier check moved into RefShape's AC-5.
- **PRs:** PR 1 is `base` + `Plateau` + the generic contract test (200 lines). PR 2 is `RefShape` (250 lines).
- **Error rename:** `missing_part` is now `missing_fill`.
- **New invariant:** a generator module never imports another generator module.
- **New Out of scope item:** combining generators, for example donor up to the frontier and then RefShape.

## Decided without you
- `SegmentFill.fill(users, rng)` receives only that segment's rows, because nothing shipped needs other segments. A pooled generator would widen the signature in its own spec.

## Shape → AC
| B | AC |
|---|----|
| B-1 | AC-1 |
| B-2 | AC-2, AC-3 |
| B-3 | AC-4 |
| B-4 | AC-5, AC-6, AC-8 |
| B-5 | AC-7 |

No behavior is without an AC, and no AC is without a behavior.

## Ready check
All the checks pass. Two points from last round still need your answer before I flip it to `ready` and commit it as `docs/specs/scenario_fills.md`:
- Is it acceptable that cobalt, grove and harbor have no RefShape scenario for now? Their segment mean at the frontier is ≤ 0.
- Issue #9 stays out of scope. Is that right?

### Me (2026-12-05T08:13:26)

now explain why we need `plateau.py` and `ref_shape.py` again

### Claude (2026-12-05T08:13:43)

Before I answer, I want one number: how far the plateau truth sits from what C's own matured users show.

### Claude (2026-12-05T08:13:59)

# What `Plateau` and `RefShape` are for, and a problem I found

## Why each exists

Each generator is one answer to the question "what is in the cells C hasn't observed yet?", and gives one possible truth.

| Generator | Its assumption | What scoring against it tells you |
|---|---|---|
| `Plateau` | Nobody earns anything more. Every user stays at their last observed value. | How much a strategy overstates the curve if growth stops: the "no growth" end. |
| `RefShape(A or B)` | Past the point where C has evidence, C grows the way market A or market B grew. | The assignment's main question (brief §3): how wrong a curve is if C really follows A, or B. A and B disagree (aurora D360 is 32 in A and 171 in B), so this one generator yields two truths that contradict each other. |

A strategy produces one fixed curve. Scored against "no growth", "grows like A" and "grows like B", it shows where that curve sits among those futures. That's the reason to have these two generators first: together they cover both ends, using only the supplied data.

## The problem: the plateau assumption contradicts C's own data

Both generators freeze users at their last value up to the frontier; `RefShape` uses that plateau there too. But C's matured users do grow over that range:

| segment | horizon | observed mean, matured users | plateau truth, all users |
|---|---|---|---|
| aurora | D120 | **31.9** | **13.1** |
| aurora | D180 | 30.7 | 14.0 |
| fjord | D120 | 44.4 | 21.0 |
| dune | D180 | 34.8 | 29.4 |

At aurora D120, the plateau truth is less than half of what C's own matured users show. And `RefShape`'s anchor `M_F` comes from that plateau, so it grows the A/B shape from a level that is already too low. Its truth is really two assumptions mixed: "recent users stop growing" before the frontier, then "C grows like A/B" after it. That's the same silent mix-in we said we'd avoid.

## Options

1. **Keep it as is.** `Plateau` stays the "no growth" end, and `RefShape`'s name says "plateau up to the frontier". The truth is honest but conservative inside C's own evidence.
2. **Recommended: before the frontier, `RefShape` follows C's own observed mean.** Each immature user gets the matured users' mean increments added to their own value. This is the same additive rule as (a), but with C's observed curve in place of the reference. Truth up to the frontier then roughly equals the observed matured mean (aurora about 31.9 at D120), so `M_F` is C's own level. It's the simplest assumption that agrees with C's data ("recent users behave like earlier ones on average"), it's deterministic, and it doesn't need `donor`.
   - Catch: wherever C's observed mean is negative or whale-driven (borealis −26 at D180, cobalt −6 at D120), that carries into the truth. More segments would then fail the `M_F > 0` check. borealis drops out, and cobalt is already out.
3. **Bring `donor` into this spec** for the part before the frontier. It's more realistic and has spread across seeds, but it brings donor-matching decisions into this spec.

I recommend option 2, with `Plateau` kept unchanged as the "no growth" end. Option 2 would also add one behavior and one AC to PR 2. Should I update issue #15 that way?

### Me (2026-12-05T08:15:55)

yes, go with option 2 and update #15

### Claude (2026-12-05T08:16:01)

I'll recompute the real-data outcomes under option 2 first, because AC-8 pins them.

### Claude (2026-12-05T08:17:02)

Lint passes. AC-5's wording is ambiguous, though ("that user's" has no clear referent), and as written it doesn't rule out a frontier at 120. I'll tighten it.

### Claude (2026-12-05T08:17:18)

I updated issue **https://github.com/rst0070/ltv-market-predict/issues/15** with option 2. The spec is still `draft`, and the lint passes.

## What changed
- **`RefShape` before the frontier:** each immature user now gets C's observed mean increments, `O(n) − O(prev)`, added to their own value. A user with no observed value gets `O(n)` itself. When recent users start at the matured average, the truth up to the frontier equals C's observed mean.
- **Behaviors:** now B-1 to B-7. RefShape is split into the frontier (B-4), the rule before the frontier (B-5), rule (a) after it (B-6) and the not-applicable checks (B-7).
- **ACs:** now 9.
  - **New AC-6** checks the rule before the frontier with exact numbers: a user at 12.5 on D40 goes to 16.5 on D50 and 22.5 on D60.
  - **Rewritten AC-5:** it now proves the frontier is 90 rather than 120, by giving C a change between D90 and D120 and checking it isn't applied.
- **PR 2 budget:** raised to 300 lines.
- **QA check:** aurora's D180 truth is now about **27.2**. It was 14.0 under the plateau, and C's observed mean there is 30.7. Recent aurora users start lower than earlier ones, which explains the gap.

## Real data under option 2 (`min_users=30`)

| segment | frontier | M_F | A | B |
|---|---|---|---|---|
| aurora | D180 | 27.2 | ✓ D360 66.6 | ✓ D360 55.0 |
| borealis | D240 | **213.6** | ✓ D360 340.1 | no reference |
| cobalt | D240 | −11.0 | nonpositive_mean | no reference |
| dune | D360 | 65.9 | ✓ (no tail) | ✓ (no tail) |
| ember | D150 | 21.1 | ✓ 32.5 | ✓ 43.6 |
| fjord | D120 | 48.6 | no reference | ✓ 128.1 |
| grove | D60 | −0.8 | no reference | no reference |
| harbor | none | — | no_frontier | no_frontier |

Which segments get a RefShape scenario is unchanged, so AC-9 stays the same.

## One thing to look at: borealis
At D240 borealis has only 69 users, one of them at +11k, so its observed mean is 210. Option 2 passes that into every immature borealis user, which gives `M_F` 213.6 and a D360 truth of 340. I recorded this in Decisions as an accepted consequence: it's what "C's observed mean is right" means, and a caller who disagrees can raise `min_users`.

If you'd rather not leave it to the caller, the alternative is to pin a minimum `min_users` in the spec (for example, 100 moves borealis's frontier to D210). I'd keep it as is. The borealis scenario then shows how a strategy fares if that whale is representative, which is a question worth testing.

From the last round, two questions are still open before I flip the spec to `ready` and commit it as `docs/specs/scenario_fills.md`:
- Is it acceptable that cobalt, grove and harbor have no RefShape scenario for now?
- Issue #9 stays out of scope. Is that right?

### Me (2026-12-05T11:05:28)

I think its better to remove `RefShape` from the spec.
for now, lets add `Plateau` only - just like adding plain one to have one example

### Claude (2026-12-05T11:06:13)

I cut the spec down to `Plateau` only and updated issue **https://github.com/rst0070/ltv-market-predict/issues/15**. It's still `draft`, and the lint passes.

## What's in it now
- **Shape:** `base.py` holds the contract (`SegmentFill`, `Scenario`, `per_segment`, `ScenarioNotApplicable`, `Reason`). `plateau.py` is the one example generator.
- **Behaviors:** B-1 to B-3 (works as a `fill`, per-segment assembly and naming, Plateau's rule).
- **PR plan:** one PR, 200 lines, 4 ACs.
- **`Reason`:** has only `missing_fill` and `unknown_segment` for now. Later generators add their own reasons there.
- **QA check:** aurora's Plateau truth at D60, D120, D180 and D360 is about 10.20, 13.13, 13.97 and 13.97. That's below C's observed matured means (15.5, 31.9, 30.7), which is the expected result when recent users are frozen.

## Removed
- **RefShape:** the frontier, the rule using C's observed mean (option 2) and rule (a) are gone, along with their 5 ACs and PR 2. RefShape is now listed in Out of scope with the other future generators.
- **What I kept:** the RefShape design we agreed is recorded as one "carried to the follow-up spec" line in Decisions, the same way `core_contract` carried Baseline. That covers the frontier, option 2, rule (a), the not-applicable checks and the borealis whale effect, so the follow-up doesn't have to repeat the discussion.

## Ready check
- ✓ the lint passes
- ✓ Shape matches what you agreed
- ✓ the ACs are Given/When/Then
- ✓ Open questions: None
- ✓ Out of scope is explicit
- ✓ the Verification plan has a runnable command
- ✓ the Contract has no mechanism

One scope question is still open: issue #9 (the guard missing `pd.NA`) stays out of scope. If that's fine, I'll flip the spec to `ready` and commit it as `docs/specs/scenario_fills.md` on a branch.
