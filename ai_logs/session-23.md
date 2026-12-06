## Session 23: 2026-12-05T17:49 UTC (0ba191cc)

### Me (2026-12-05T17:49:03)

Read @notebooks/01_explore_markets.ipynb (with output) and deeply understand this project @README.md , @src/ltv/scenario/ 

before i was thinking like i will let ai to find some data feature, and generate "scenarios"
but now i think its better to reference market A/B's existing VTD curve and use that as scenario (instead of inventing new one, reuse real growth pattern)

investigate the data, and discuss about this (no code change)
since im not that familiar with statistics, lets talk about how we can approach segment by segment pattern

### Claude (2026-12-05T17:49:04)

I'll start with the notebook, the scenario code, and the brief, then look at the data directly.

### Claude (2026-12-05T17:49:25)

Now let me look at the numbers directly. First, the A/B reference curves and how their growth patterns compare.

### Claude (2026-12-05T17:51:25)

# Using A/B curves as scenarios

Using real A/B growth patterns instead of invented futures is a good move. It replaces "AI makes up a future" with "a future that actually happened somewhere", which is easier to defend and explain. But the data shows three problems that change how the idea should be used. A/B shapes work best as a **set of plausible futures** for testing strategies. They should not be read as the expected future for C.

All numbers below come from throwaway scripts in the scratchpad. No repo files were changed.

## What the data says

### 1. Shape depends more on the market than on the segment
Growth from D90 to D360 (D360 value ÷ D90 value):

| segment | A | B |
|---|---|---|
| aurora | 3.5 | 7.7 |
| dune | 1.4 | 2.6 |
| ember | 2.4 | 3.7 |
| iris | 2.5 | 4.1 |

B grows more than A in every segment that has both. In the late horizons, A curves tend to flatten (dune A, ember A and iris A add about 0 from D270 to D360) while B curves keep climbing. So the same alias doesn't give the same shape.

### 2. On A/B's own data, borrowing the other market's shape lost to Baseline's straight line
A and B have 8 curves observed with at least 500 FTDs all the way to D360, so I could backtest with real answers. I cut each curve at D150 (about where C stops) and predicted D360 three ways:

| method | median error at D360 |
|---|---|
| Baseline's straight-line trend | **22%** |
| same segment, other market's shape | 36% |
| median shape of all other curves | 32% |

The sample is small, and A/B curves are smooth with large samples, which suits a straight line. Still, it's real evidence against assuming a borrowed shape is better. This kind of check (cut a real A/B curve, predict the rest) could be added as a fixture type: real long-horizon truth that you don't have to invent.

### 3. C grows more slowly than both A and B
Measured on the same C users (only users who reached both horizons), so the change in which users are counted at each horizon doesn't distort it:

| D90→D180 | C | C without top 1% | A | B |
|---|---|---|---|---|
| aurora | 1.32 | 1.41 | 1.45 | 3.81 |
| dune | 1.09 | 1.03 | 1.32 | 1.65 |
| borealis | 0.62 | 1.01 | 1.80 | — |
| cobalt | 0.09 | 0.93 | 1.81 | — |

So a set of futures built only from A/B would be **optimistic**. C's own slower growth and Plateau need to be in the set as well.

### 4. Parts of the reference curves are not real growth patterns
- **Extrapolated tails are Baseline's straight line.** cobalt A has 10 of 17 points extrapolated, and from D90 on it adds exactly 8.75 every window. Using that as a scenario tests Baseline against its own assumption.
- **Flat stretches come from the monotone constraint.** Declines were turned into zeros, as in dune A after D240 and fjord B from D180 to D330.
- **Single-user jumps.** fjord B doubles from D330 to D360.
- **Thin references.** borealis B (117 FTDs), grove A (113), harbor A (154) never reach 500.

Only the parts that are observed with at least 500 FTDs count as a real pattern.

### 5. The fill has to work user by user
Over a 60–90 day window, about **78% of C users don't change at all**. About 17% go up, about 5% go down, and the top 1% of movers carry 50–75% of all movement. How much a user grows barely depends on their value so far (rank correlation about 0.05–0.15).

So **scaling each user's value by the reference ratio is wrong**. A user at −27,657 would become more negative, and every user would grow smoothly, which real users don't. A fill that matches the data would:

1. take real growth amounts from C users who did reach the later window (call them donors), which keeps the zeros, the whales and the negatives;
2. assign those growth amounts at random to the users who haven't reached it yet;
3. rescale them so the segment average follows the target shape.

In short, the reference supplies the average path, and C's own users supply what individual growth looks like.

## How this changes the scenario idea

**Rule 1: a strategy shouldn't be tested only on futures built from its own assumption.** If the scenario is "C follows aurora-A" and the strategy is "use aurora-A's shape", it passes by construction. Each segment needs a small set of futures, and the spread of a strategy's error across them is the result that matters.

A set per segment could be:

| future | where it comes from | role |
|---|---|---|
| Plateau | already built | low end: no further growth |
| C's own trend | C's same-user growth continued | "C stays C" |
| A shape | same segment, observed part only | real, slower growth |
| B shape | same segment, observed part only | real, faster growth |
| shape from another segment | e.g. iris B, juniper B | "the alias guess was wrong" |

**Rule 2: scenarios measure one kind of uncertainty. Report the other separately.** In plain terms:
- **Sampling noise** is about which users you happened to get. If you drew another 900 dune users, D90 would differ. The ±1.96·SE band in the notebook shows this, and it is already ±45–65% at D30.
- **Shape uncertainty** is about how the curve continues after the data ends. The spread across scenarios shows this.

Both belong in the final uncertainty statement, measured in different ways.

## Segment by segment

| group | segments | what C has | reference | what scenarios can test |
|---|---|---|---|---|
| **1. Long C data** | dune, aurora | ≥500 FTDs to D210 / D180 | A and B mostly observed | The main use case. Tail D210–D360 is the open question. C's growth is at or below A's, so A and B together cover the realistic range and B is the optimistic case. |
| **2. Whale-dominated** | borealis, cobalt | ≥500 FTDs to D150, but one user flips the sign | borealis: A only. cobalt: A real only to D60 | Shape matters less than whales here. Scenarios should vary what large users do next (recover, stay, deepen). cobalt has no real reference shape after D60, so only shapes from other segments are honest options. |
| **3. Reference-led** | ember, fjord | never reaches 500 FTDs | fully observed (ember A+B, fjord B) | Can a reference-only strategy work, and how do you set C's level? ember's C D30 is 0.5 against A's 5.7, so a level ratio is unreliable even before shape. |
| **4. Too thin** | grove, harbor | 71 and 19 users | thin as well | The scenario's truth is an average over 19 users that are mostly made up, so the score reflects the generator, not the strategy. Here scenarios should check that strategies **abstain**, not measure their accuracy. |

## Decisions for you

1. **Add "cut an A/B curve" as a third fixture type?** It's the only place with real D360 truth, and it already gave the most useful result above (the straight line beat the borrowed shape).
2. **Accept the user-level fill design**: real C users' growth amounts, rescaled to a target average path, rather than per-user ratios.
3. **Only use the observed parts of the references** (≥500 FTDs) as shapes, and never the extrapolated tails?
4. **Group 4 (grove, harbor):** treat it as an abstention test only, rather than an accuracy test?

My recommendation is yes to all four. If any of them is wrong for your goals, that would change the design most.

### Me (2026-12-05T18:00:15)

for the total scenarios, I think, we can just have the three and drop others:
- C's own shape
- following A
- following B

with fixing this, lets discuss about the spec for this
- actual spec for each scenario
- dropping the plateau
- updating any wrong doc (except already finished spec doc)

### Claude (2026-12-05T18:02:18)

I've drafted the shape for the redesign. Before the draft, one correction to what I suggested last time, plus the sensitivity check behind it.

**Correction.** The existing `scenario_fills` spec (issue #15) already records this decision: *"Truth is a segment mean, so the only scored output of a fill is the sum of its hidden cells."* So my "resample real users' growth" idea adds randomness without changing what gets scored. The draft below uses a simple rule with no randomness: each hidden cell is the user's own last observed value plus the segment's average growth after that point. This is the "RefShape rule (a)" already written down in issue #15's Decisions.

**Prototype on real data** (D360 truth for each scenario; *F* = the last horizon with at least `min_users` users who have reached it):

| segment | F at 500 | c_pace | follow_A | follow_B |
|---|---|---|---|---|
| aurora | D180 | 39.9 | 69.4 | 56.4 |
| borealis | D150 | 40.1 | n/a (C's D150 mean is −3.7) | n/a (no usable B curve) |
| cobalt | D150 | −160.9 | n/a (C's D150 mean is −37.8) | n/a (no B curve) |
| dune | D210 | 50.1 | 38.8 | 49.5 |
| ember, fjord, grove, harbor | none | n/a | n/a | n/a |

With `min_users=30` the results swing a lot (fjord c_pace 200, follow_B 344; borealis follow_A 151 from one D240 whale). That's why the draft defaults to 500.

## Shape

```mermaid
flowchart LR
  U["one segment's users"] --> F{"frontier F = last horizon with at least min_users matured"}
  F -->|"none"| NA["ScenarioNotApplicable no_frontier"]
  F --> UP["up to F: C same-user mean growth per horizon"]
  UP --> PAST{"past F: which generator"}
  PAST -->|"CPace (new)"| CP["C's recent pace per day x days"]
  PAST -->|"FollowReference A or B (new)"| FR["C level at F x reference growth / reference at F"]
  CP --> ADD["hidden cell = user's last observed value + sum of growth after it"]
  FR --> ADD
```

```diff
  src/ltv/scenario/
    base.py            + Reason: no_frontier, no_reference, nonpositive_anchor
                       + shared growth rule (frontier, same-user growth, add-growth fill)
-   plateau.py
+   c_pace.py          CPace(min_users=500)                              name "c_pace(min_users=500)"
+   follow_ref.py      FollowReference(reference, market, min_users=500) name "follow_A(min_users=500)"
  tests/
-   test_scenario_plateau.py
+   test_scenario_c_pace.py, test_scenario_follow_ref.py
~   test_scenario_contract.py   SHIPPED = [Plateau] → the three configurations
~ README.md                     fixtures section: three real-pattern futures, no "AI proposes"
```

**Behaviors**
- **B-1** Plateau is removed. `ltv.scenario` ships exactly two generators: `CPace` and `FollowReference` (market `A` or `B`). That makes three scenarios.
- **B-2** Shared rule: a hidden cell holds the user's value at their last observed horizon (0 if none), plus the segment's growth for every horizon after that, up to n. Known cells are never changed. The fill is deterministic and doesn't use `rng`.
- **B-3** Up to F, growth at horizon n is the **same-user** mean of `vtd_n − vtd_prev`, taken over users who have reached n. Measuring on the same users avoids the cohort-mix effect.
- **B-4** `CPace`, past F: growth = pace × (n − prev). Pace is the same-user mean of `(vtd_F − vtd_G) / (F − G)`, where G is the latest horizon at or before F − 90. A negative pace is allowed.
- **B-5** `FollowReference(market)`, past F: growth = `M_F × (ref(n) − ref(prev)) / ref(F)`. `M_F` is C's mean at F, and `ref` is the published curve for that segment in that market.
- **B-6** Not applicable, with a reason: no F → `no_frontier`. The segment has no curve in that market, or the curve has NA at F or later → `no_reference`. `M_F ≤ 0` or `ref(F) ≤ 0` → `nonpositive_anchor`.
- **B-7** Each name encodes the generator, the market and `min_users`. So do the README docs: the Scenario row and the "Several scenarios per segment" and "AI proposes, I approve" bullets are rewritten to describe the three real-pattern futures.

## Decide (you)
1. **Reference tail.** aurora's A curve is extrapolated from D270, B's from D240, borealis A's from D300. Should `FollowReference` use the published curve as it is (my assumption), or only the parts observed with at least 500 FTDs? Only-observed makes those cases `no_reference`, which leaves just dune with A/B futures.
2. **Small segments.** At 500, ember and fjord get no scenarios at all. Should they get their own fixture with a lower `min_users` (e.g. 100: fjord's F becomes D60 and follow_B gives 344), or should they stay abstention-only along with grove and harbor?
3. **Negative anchors.** borealis and cobalt get only `c_pace` because their C mean at F is negative (one whale each). Is that acceptable, or should those cases count as "can't form this future", which is what B-6 does now?

## Assumed
- Truth only depends on sums, so the rule is deterministic and adds no user-level randomness.
- `min_users` defaults to 500 (the production threshold). The caller can set it per segment through `per_segment`.
- The pace window is about 90 days before F.
- `c_pace` is close to Baseline's straight-line assumption, so Baseline has a home advantage on that one scenario. A and B are the counterweights.
- `CPace` and `FollowReference` are one module each. A and B share a module and are told apart by `market`.
- Issue #15 and `core_contract.md` stay unchanged as finished specs. The new spec states that it replaces issue #15's B-3 (Plateau).

## Looked up
- Plateau is used only in `src/ltv/scenario/plateau.py`, `tests/test_scenario_plateau.py` and `tests/test_scenario_contract.py` (`SHIPPED`). The notebook doesn't use it.
- `SegmentFill.fill(users, rng)` only sees one segment's rows, so `FollowReference` takes the reference when it's built.
- Issue #15 is still **open** with `status: draft`, even though PR #16 merged it. You may want to close it.
- README lines 84–91 describe scenarios as "generated futures" that are "AI proposed". Those lines are the doc that's now wrong.

Point at anything wrong. Once the shape is agreed, I'll write the spec (Contract, ACs, PR plan) to `docs/specs/`.

### Me (2026-12-05T18:07:05)

decisions:
1. follow as is
2. allow lower min_users to get the data
3. explain again - i think whale is also data - not the reason to drop it

### Claude (2026-12-05T18:07:14)

You're right that a whale is data. B-6 never removes the whale, though. The problem is a sign flip in the scaling, which is easier to see with numbers. Let me compute the alternatives.

### Claude (2026-12-05T18:07:49)

## Why borealis and cobalt fail (it isn't about removing the whale)

The whale stays in the data in every version. Its known cells are never touched, and its own last value carries into the truth. The question is only how the **reference's growth is scaled** for everyone else.

`FollowReference` as drafted reads "follow A" as **"grow by the same percentage as A"**:

```
C's growth past F = A's growth × (C level at F ÷ A level at F)
```

A percentage of a negative number has no sensible meaning. Here is cobalt:

| cobalt, from D150 | C level | factor | A from D150 to D360 | C future under "same %" |
|---|---|---|---|---|
| | −37.8 (one whale) | −37.8 ÷ 16.6 = **−2.28** | goes **up** about 20 | goes **down** about 44 (−35.7 → −79.6) |

So "follow A" turns into "do the opposite of A, 2.3 times as hard". The whale would count twice: once in its own value, which is correct, and again as a multiplier that reverses every other user's future growth, which is not. borealis is milder (factor −0.25: A's growth makes C fall slightly), but it's the same problem. B-6 refuses this case because a percentage of a negative level can't be computed. The whale has nothing to do with it.

## The other reading: "gain what A gains"

`absolute`: C's users gain the same VTD amounts that A's users gain after F. There's no factor, so the sign doesn't matter.

| D360 truth | relative ("same %") | absolute ("same gain") |
|---|---|---|
| borealis, A | 0.4 (falls) | **39.4** |
| cobalt, A | −79.6 (falls) | **−16.0** (the whale keeps it negative, and it rises like A) |
| aurora, A | 69.4 | 44.1 |
| aurora, B | 56.4 | 111.7 ⚠ C's level is about 1/3 of B's, yet it gains B's full amounts |
| dune, A | 38.8 | 38.5 |
| dune, B | 49.5 | 54.3 |

Neither reading wins everywhere. `relative` breaks when C's level is ≤ 0, and `absolute` breaks when C's level is far from the reference's (aurora vs B).

## Proposal: a `scale` parameter, chosen explicitly per segment

```diff
- FollowReference(reference, market, min_users=500)
+ FollowReference(reference, market, min_users=500, scale="relative")   # "relative" | "absolute"
+   name: "follow_A(min_users=500, scale=relative)"
```

- **B-5** changes to: `relative` gives `M_F × Δref / ref(F)`, and `absolute` gives `Δref`.
- **B-6** changes to: `relative` with `M_F ≤ 0` or `ref(F) ≤ 0` raises `nonpositive_anchor`. `absolute` never raises it.
- The caller sets `scale="absolute"` for borealis and cobalt, so the choice appears in the fixture name. No fallback happens without anyone seeing it, which the spec in issue #15 rules out. The whale stays, and those segments get all the futures they have a reference curve for: three for borealis (B has no usable curve, so follow_B stays `no_reference`) and two for cobalt (there is no cobalt B curve).

## Your decisions folded in
- **(1) The reference is used as it is.** That includes extrapolated tails. It's no longer an assumption.
- **(2) Lower `min_users` is allowed.** The caller sets it per segment, so ember, fjord and others can get futures at e.g. 100 or 30, and the value shows in each name. The default stays 500.

## Still assumed
- The fill has no randomness and doesn't use `rng`.
- The pace window is about 90 days before F.
- `c_pace` favours Baseline somewhat, and A and B balance that.
- Issue #15 and `core_contract.md` aren't edited.

If the `scale` parameter is right, the shape is complete and I'll write the spec file next.

### Me (2026-12-05T18:09:06)

scale param is good, and i think its better to set "relative" as default

### Claude (2026-12-05T18:09:10)

Agreed: `relative` is the default, so the shape is final. Writing the spec now.

### Claude (2026-12-05T18:09:31)

Before writing ACs with pinned values, I'll fix the exact definitions (day 0 = 0 as the base horizon) and recompute the real-data numbers under them.

### Claude (2026-12-05T18:10:17)

The definitions are fixed and the numbers are recomputed. Writing the spec file now.

### Claude (2026-12-05T18:11:11)

Lint the spec:

### Claude (2026-12-05T18:11:13)

The spec lint passes. Now the README, which still describes scenarios as AI-invented futures:

### Claude (2026-12-05T18:11:34)

I wrote the spec to `docs/specs/scenario_futures.md` (`status: draft`) and updated `README.md`. Both changes are uncommitted on `feat/explore-notebook`. The spec should be merged to `main` before PR 1 starts.

## Decide (you)
1. **Spec id `scenario_futures`.** It becomes the test-name prefix (`test_scenario_futures__ac_<n>`) and can't change once a PR is open.
2. **Pinned values at `min_users=30`.** The Shape table shows ember, fjord and grove at 30, but no AC pins those numbers, only the 500 ones (AC-5, AC-9). Should a low-`min_users` case get its own AC?
3. **Editing `test_scenario_fills__ac_1`.** Deleting Plateau means the generic contract test from the old spec has to change: it now runs each generator only on the segments where it applies. That edits a test belonging to a finished spec. Is that OK?
4. **Issue #15** (the `scenario_fills` spec) is still open with `status: draft`. Close it, or leave it?

## Decided without you
- **The fill rule.** A segment's first horizon (D7) counts its growth from day 0 at value 0. The same day-0 start is the fallback for the c_pace window when the frontier F is before D97, because then no horizon sits 90 days before F.
- **Order of the "not applicable" checks.** `no_frontier` is checked first, then `no_reference`, then `nonpositive_anchor`, so each segment gets one clear reason.
- **`no_reference` rule.** It is raised when the reference is NA at F or any later horizon. That's why grove's A curve (NA from D150) is `no_reference` even at `min_users=30`.
- **Two PRs, about 250 lines each.** PR 1 is the shared rule, `CPace` and the Plateau removal. PR 2 is `FollowReference`. Each is small and can be tested on its own.
- **Never touch** includes `core_contract.md`, `baseline.md` and `strategies/**`, because they are finished or out of scope.
- **README.** I rewrote the Scenario row and the fixture rules: the three futures, no AI-invented futures, no user removed. I also adjusted one line in "Use of AI".

## Shape → AC
| B | AC |
|---|----|
| B-1 | AC-1 |
| B-2 | AC-2, AC-4 |
| B-3 | AC-3 |
| B-4 | AC-6 |
| B-5 | AC-7 |
| B-6 | AC-8 |
| B-7 | AC-5, AC-9 |

No orphans in either direction.

## Not confirmed in code
- The pinned real-data values (39.91, 69.42 and so on) come from a prototype script, not the real `per_segment` → `scenario_fixture` path. They should match because truth is the same mean, but nothing has run them through the real path yet.
- The small worked examples in AC-2, AC-3, AC-6 and AC-7 were checked by hand, not by running code.
- I assumed `check_cohort` accepts AC-7's negated synthetic users. Negative values are valid data, but I didn't run it.

## Ready check
- ✓ `spec_parse.py` exits 0
- ✓ Shape section matches what you agreed: three futures, `scale` defaulting to `relative`, reference used as published, `min_users` set by the caller
- ✓ Every AC is in Given/When/Then form
- ✓ Open questions is empty
- ✓ Out of scope is stated
- ✓ Verification names a runnable command (`uv run pytest -q`)
- ✓ Contract has no implementation steps
- ✗ `status` stays `draft` until you confirm the four items above
