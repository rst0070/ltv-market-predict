## Session 18: 2026-12-05T11:44 UTC (a3a7b65c)

### Me (2026-12-05T11:44:08)

in this we will discuss making spec for "baseline" logic creation - which is described @data/ASSIGNMENT_BRIEF.md - "Existing methodology"

what im expecting is that spec will define how the logic works, and ask for making `src/ltv/strategies/baseline.py`

deeply investigate the logic, and show me the spec

### Claude (2026-12-05T11:44:47)

Reverse-engineering the production fit from the A/B curves now. Their `extrapolated` rows show exactly how production fits the trend, so I'm checking which fit variant reproduces them.

### Claude (2026-12-05T11:46:05)

Here's the draft **shape** for the Baseline spec. Per the spec workflow, we agree on this picture first. After that I expand it into `docs/specs/baseline.md` with the contract, ACs and PR plan.

## How production actually works (checked against the A/B data)

The brief's 5 steps leave the important details open. Five A/B segments carry `extrapolated` rows, so I tested fit variants against them:

| fit variant | reproduces A/B extrapolations? |
|---|---|
| **OLS, `vtd ~ horizon_days`, all reliable points (monotone-adjusted), floor 0, then running max** | **✓ all 5 segments, every value within 0.01** |
| same, x = horizon index | ✗ |
| last 3 / 4 / 5 points only | ✗ |

```
A/cobalt  actual  10.79 13.71 16.63 19.54 22.46 25.37 28.29 31.21 34.12 37.04
          ours    10.79 13.71 16.63 19.54 22.46 25.37 28.29 31.21 34.12 37.04
A/aurora  actual  25.46 27.05 29.65 32.24   ← 270 is clamped by the final running max
          ours    25.46 27.04 29.64 32.24
```

Other facts from the same file:
- In a fitted segment, observed points below 500 are **replaced** by the trend. For example, A/borealis D300 had 267 FTDs and shows a trend value.
- Segments that can't be fitted (fewer than 4 reliable points) still publish sub-500 observed values. A/grove has 113 FTDs and B/borealis D40 has only 4. They are blank only where no user has matured.

## Flow

```mermaid
flowchart LR
  EV["Evidence.cohort (segment rows only)"] --> AGG["per horizon: ftd_count, mean vtd"]
  AGG --> REL{"ftd_count >= min_ftd (500)"}
  REL -->|reliable| MON["running max over reliable points"]
  MON --> K{"reliable points >= min_points (4)"}
  K -->|yes| FIT["OLS vtd ~ horizon_days"]
  FIT --> EXT["unreliable horizons: max(0, line)"]
  EXT --> FIN["running max over whole curve"]
  K -->|no| ABS["unreliable horizons: unavailable"]
  FIN --> C["Curve (17 HorizonEstimates)"]
  ABS --> C
  MON --> C
```

## Target shape

```diff
  src/ltv/
    strategy.py            (unchanged: Strategy ABC, HorizonEstimate, check_curve)
+   strategies/
+     __init__.py
+     baseline.py          Baseline(Strategy): name="baseline", __init__(min_ftd=500, min_points=4)
+ tests/test_baseline.py
+ docs/specs/baseline.md
```

## Behaviors

- **B-1** For each horizon N, `ftd_count` is the number of the segment's users with a non-NA `vtd_dN`, and the value is their mean. A horizon is *reliable* when `ftd_count >= min_ftd`.
- **B-2** Reliable horizons are emitted as `source="observed"` with value = running max of the reliable means. The first point is kept as is, even if negative. The reason gives the count and the raw mean, and says when the value was lifted.
- **B-3** With at least `min_points` reliable horizons, every unreliable horizon gets `max(0, a + b·N)` from an unweighted OLS of the adjusted reliable values on `horizon_days`, then a running max across the whole curve. These are `source="c_extrapolated"`.
- **B-4** With fewer than `min_points` reliable horizons, the reliable ones are still emitted per B-2 and every other horizon is `unavailable`. The reason names the count and the threshold.
- **B-5** A segment with no users in the cohort gets 17 `unavailable` estimates.
- **B-6** Baseline reads only the requested segment's cohort rows. It ignores `reference` and other segments, never mutates evidence, is deterministic, and every curve passes `check_curve`.
- **B-7** Golden check: given a synthetic cohort whose reliable means equal A/cobalt's (and A/aurora's) published observed points, Baseline returns the published extrapolated values within 0.01.

What this gives on real Market C (preview):

| segment | reliable | result |
|---|---|---|
| aurora | 11 (≤D180) | fitted, D360 ≈ 74.4 |
| borealis | 10 (≤D150) | fitted, D360 ≈ 7.1 (running max hides raw means of −3.7 from D60 on) |
| cobalt | 10 (≤D150) | fitted, D360 ≈ 26.4 (running max hides raw −37.9 at D150) |
| dune | 12 (≤D210) | fitted, D360 ≈ 58.1 |
| ember, fjord, grove, harbor | 0 | no fit |

## Decide (you)

1. **Unfittable segments (fewer than 4 reliable points).** The two options give different outputs:
   ```
   A (strict, as drafted in B-4)       B (as A/B production published it)
   reliable -> observed                every horizon with >=1 user -> observed (running max)
   rest     -> unavailable + reason    horizons with 0 users -> unavailable
   C/ember: 17 x unavailable           C/ember: D7..D150 valued from 393..48 users
   ```
   I recommend **A**. Baseline is the benchmark, and B would publish values from 5 users (C/harbor). That conflicts with the brief's "insufficient support" framing. The cost is that A is not a byte-for-byte copy of what production did here.
2. **Backtest builder.** `core_contract` carried "Baseline + backtest" into the follow-up spec. Should this spec include `backtest_fixture`, or keep it Baseline-only? I recommend Baseline-only, matching your request, with backtest as its own spec.
3. **Spec id:** `baseline`. Is that OK?

## Assumed

- Monotonicity is a **running max** (carry the earlier value forward), not isotonic/PAVA averaging. Flat runs like A/dune 33.46 ×4 and A/harbor 56.07 ×3 fit this, but processed data can't prove which method was used.
- Threshold is `>=` 500, not `>`. No C cell sits exactly at 500. The closest is borealis D180 at 496.
- The zero floor is applied to the trend value before the final running max, so negative reliable points plus a negative trend give 0.
- `min_ftd` and `min_points` are constructor parameters with defaults 500 and 4. Evaluation can then probe the threshold, which matters for borealis D180 at 496.
- New package `src/ltv/strategies/` alongside the existing `strategy.py`, which stays unchanged.
- Reason text is free-form, but it always names the count, and the threshold wherever that decided the outcome.

## Looked up

- Reliable horizons are always a **prefix** of the 17. `days_observed >= N` is monotone in N, so `ftd_count` never increases. There are no interior gaps to interpolate, and "unsupported" means "after the last reliable horizon".
- `Strategy` requires a class-level `name`. `Evidence` holds the whole market's cohort plus the raw reference. `check_curve` enforces 17 horizons, valid sources, and None ⇔ unavailable (`src/ltv/strategy.py`).
- `core_contract.md` Decisions already fix `min_ftd=500` as Baseline's own parameter and a fit of vtd against horizon_days over monotone-adjusted points. The A/B reproduction above confirms that fit.
- There is no `src/ltv/strategies/` yet. Tests run with `uv run pytest -q`.

Point at anything that's wrong. Once the shape is agreed, I'll write `docs/specs/baseline.md`.

### Me (2026-12-05T11:48:28)

decisions:
1. go with A
2. baseline only. 
3. yes that id works

branch off and make the doc and open PR

### Claude (2026-12-05T11:49:59)

I wrote the spec to `docs/specs/baseline.md` on branch `docs/baseline-spec` and opened PR #19: https://github.com/rst0070/ltv-market-predict/pull/19

The spec passes the format checker and every ready check, so it's marked `status: ready`. The implementation itself hasn't been written yet.

## Decide (you)
1. **Two tests read the real Market C data.** AC-4 checks that ember, fjord, grove and harbor come out fully unavailable, and AC-8 pins the D360 values (aurora 74.41, borealis 7.11, cobalt 26.43, dune 58.09). That catches changes in the real output, but those tests break if the data changes. `core_contract` AC-2 already does the same, so I kept it. Drop AC-8 if you'd rather not tie tests to the data.
2. **Never touch** covers every existing module (`data.py`, `strategy.py`, `evidence.py`, `evaluate.py`, `fixtures.py`, `scenario/**`, `data/**`). Baseline doesn't need to change any of them, but it does make the implementer stop if the contract turns out to be missing something.

## Decided without you
- **A single implementation PR**, with a 350-line budget. The whole thing is one module plus its tests, so splitting it would leave half a strategy.
- **Invalid settings are rejected.** `min_ftd` or `min_points` that aren't positive ints raise `ValueError` when Baseline is created (AC-9, under B-1), so a typo can't quietly change the threshold.
- **Running max for monotonicity, and `>=` for the 500 threshold.** Both were in the Assumed list and you didn't object, so they're now recorded as Decisions with their reasons.

## Behavior → test mapping
| Behavior | Tests |
|---|---|
| B-1 | AC-1, AC-9 |
| B-2 | AC-2 |
| B-3 | AC-3, AC-8 |
| B-4 | AC-4 |
| B-5 | AC-5 |
| B-6 | AC-6 |
| B-7 | AC-7 |

Every behavior has a test and every test traces to a behavior.

## Not confirmed in code
- **Running max vs PAVA averaging.** The A/B data fits a running max but can't fully rule out PAVA averaging. The trend fit matches either way.
- **What production does with exactly 500 FTDs.** No cell in the data sits at exactly 500, so `>=` vs `>` is untested.

The next step is implementing it test-first, with each test named `test_baseline__ac_<n>`.
