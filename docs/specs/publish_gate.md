---
id: publish_gate
status: implemented
owner: Wonbin Kim
decision: D9 (docs/decisions.md)
---

# Publish gate: blank or flag cells stretched too far from their anchor

## Intent

Owner decision D9 adds a layer after the segment strategies. It looks at one finished curve and decides, cell by cell, whether the value is published, published with a flag, or left blank. The evidence and the reasoning are in [../publish_gate.md](../publish_gate.md); this spec only fixes what the code does.

The gate never changes a value. A cell is either returned as it came, returned with a flag added to its reason, or turned into `unavailable`.

A later notebook (04) applies the gate to each segment's chosen strategy, shows the data and plots, and gives the final result. So the module also has to **expose its working** (anchor, distance, zone, expected error per cell), not only the final curve.

## Shape

```mermaid
flowchart LR
  EV["Evidence"] --> S["inner Strategy (CHOSEN)"]
  S --> C0["Curve"]
  EV --> AN["anchor(points)"]
  AN --> Z["zone per cell: distance = horizon / anchor"]
  BD["Bands (from calibrate)"] --> Z
  C0 --> Z
  Z --> C1["Curve: publish / flag / unavailable"]
  Z --> T["explain(): one row per cell"]
```

```diff
  src/ltv/
+   gate.py              Rule, Bands, anchor, calibrate, explain, Gated, coverage, score_zones
  tests/
+   test_gate.py
```

`gate.py` imports only the shared core (`ltv.strategy`, `ltv.evidence`, `ltv.horizons`, `ltv.fixtures`, `ltv.evaluate`, `Baseline`). It is not a segment file, so the "never another segment's file" rule does not apply to it. Notebook 03 is unchanged.

## Contract

```python
@dataclass(frozen=True)
class Rule:
    min_ftd: int = 500          # support rule used for the anchor (same as Baseline)
    flag_above: float = 2.0     # distance above this is flagged
    blank_above: float = 6.0    # distance above this is blank

def anchor(points: Points, min_ftd: int = 500) -> int | None: ...
def calibrate(reference, segments, last_known=(30, 60, 90, 120, 180), rule=Rule(),
              edges=(2.0, 3.0, 4.0, 6.0)) -> Bands: ...
def explain(curve: Curve, evidence: Evidence, bands: Bands, rule=Rule()) -> pd.DataFrame: ...
class Gated(Strategy): __init__(self, inner: Strategy, bands: Bands, rule=Rule())
def coverage(curve: Curve) -> float: ...
def score_zones(scores: pd.DataFrame, fixtures, rule=Rule()) -> pd.DataFrame: ...
```

`Bands` is a frozen object holding one row per distance bin: its edges, `cells`, `median_ape`, `mean_ape`, `p80_ape`, `share_off50`, `median_signed`. It has `.table` (a DataFrame of those rows, for notebook 04) and `.lookup(distance)` (the row for a distance).

## Behaviors

**Anchor**

- **G-1** `anchor(points)` is the last horizon `n` with `ftd_count[n] >= min_ftd` whose mean is **strictly greater** than every earlier qualifying mean (the running-max lift). Horizons below `min_ftd` are ignored. Ties do not lift. Negative means are valid: the first qualifying horizon is a lift, even when negative.
- **G-2** `anchor` is `None` when no horizon has `ftd_count >= min_ftd`.
- **G-3** `anchor` reads only `points.ftd_count` and `points.mean`. No user rows, no SE (D5, D6).

**Zones**

- **G-4** `distance = horizon / anchor`. A horizon at or before the anchor has distance ≤ 1.
- **G-5** Zone by distance: `publish` when `distance <= flag_above`; `flag` when `flag_above < distance <= blank_above`; `blank` when `distance > blank_above`. The edges are inclusive on the lower zone: exactly 2.0 is `publish`, exactly 6.0 is `flag`, 6.0 + ε is `blank`.
- **G-6** When `anchor` is `None`, every cell is `publish` and the curve is returned unchanged. Reference-only and unavailable curves (D2, D3, D8a) are not the gate's business.

**The gated curve**

- **G-7** `Gated(inner, bands, rule).estimate(evidence)` runs `inner.estimate` and then applies G-4 to G-6 to each cell. It returns 17 `HorizonEstimate`s that pass `check_curve`.
- **G-8** A `publish` cell is returned exactly as the inner strategy gave it. A cell whose source is already `unavailable` is returned as is, in every zone.
- **G-9** A `flag` cell keeps its value and source. Its reason is the inner reason followed by `; flag: {d:.1f}x its anchor D{a} ({n} users), expected error {mean_ape:.2f}, {share_off50:.0%} of such cells off by more than half`. `n` is `ftd_count` at the anchor.
- **G-10** A `blank` cell has `value=None`, `source="unavailable"`, and the reason `gate: D{h} is {d:.1f}x its anchor D{a} ({n} users), over {blank_above:g}x; expected error {mean_ape:.2f}, {share_off50:.0%} of such cells off by more than half. Reader convention: hold the last published value`.
- **G-11** The gate never changes a value: for every cell, the gated value is the inner value or `None`.
- **G-12** `Gated` is deterministic and keeps no state between calls. Applying the gate to its own output changes nothing: a flag note already at the end of a reason is not added again. It does not change the evidence it is given. Its `name` is `f"{inner.name}+gate"`, set per instance. Because `Strategy.__init_subclass__` requires a non-empty class attribute `name`, the class also sets a placeholder, which each instance overrides.
- **G-13** `Rule` and `calibrate` reject non-positive or non-numeric values with `ValueError`, as `Baseline` does. `Rule` requires `0 < flag_above < blank_above`, and `calibrate` requires strictly increasing `edges` whose first value equals `rule.flag_above` and whose last value equals `rule.blank_above`, so flagged cells never share a band with published ones.

**Calibration**

- **G-14** `calibrate(reference, segments, ...)` builds the A/B mask fixtures (`ab_mask_fixtures`, truth ≥ 500 FTDs, `last_known` as given), runs `Baseline()` through `evaluate`, and keeps cells that were valued, have a non-zero truth, and belong to a segment in `segments`. Each cell's distance is `horizon / anchor(fixture.known[segment].target)`. Cells are binned by `edges` (`(0, 2]`, `(2, 3]`, `(3, 4]`, `(4, 6]`, `(6, ∞)`), and each bin gets the columns of `Bands`.
- **G-15** On the supplied data, with `segments` set to C's eight segments, `calibrate` reproduces the table in [../publish_gate.md](../publish_gate.md) §3a to two decimals (`mean_ape` 0.18, 0.30, 0.37, 0.47, 0.67). If a difference comes from how cells with a zero truth are counted, this spec's rule wins and the doc's table is corrected.
- **G-16** A bin with no cells makes `calibrate` raise `ValueError` naming the bin, because a band with no evidence must not be invented. `Bands.lookup` of a distance in such a bin cannot occur after that.
- **G-17** `segments` decides which curves calibrate the bands. Passing a segment list without one segment gives the leave-one-segment-out bands used to score that segment without leaking its own errors.

**Showing the working**

- **G-18** `explain(curve, evidence, bands, rule)` returns a DataFrame with one row per horizon and the columns `horizon, inner_value, inner_source, anchor, distance, zone, expected_error, share_off50, value, source, reason`. `inner_value` is the value before the gate (kept even when `value` is `None`). `anchor`, `distance`, `expected_error` and `share_off50` are NaN where there is no anchor. `Gated.estimate` builds its curve from this same function, so the table and the curve cannot disagree.
- **G-19** `coverage(curve)` is the share of the 17 cells whose `value` is not `None`.
- **G-20** `score_zones(scores, fixtures, rule)` takes a ScoreTable from `evaluate(inner, fixtures)` and returns it with `anchor`, `distance` and `zone` added per row, computed from each fixture's own known points. It lets notebook 04 compare the error of cells the gate would publish, flag or blank. Rows whose inner outcome is abstained keep their NaN errors.

## What it means for evaluation

- **A gated curve with a blank has no WAPE** (`curve_scores`: a curve with any abstained cell is NaN), so `evaluate(Gated(...))` cannot rank it against its inner strategy by median WAPE. D7 already says a blank is not a failure. The gate's own test is separation and coverage: error on published cells against error on cells it would blank, via `score_zones`. Coverage is reported with it.
- **Calibrate on the segments you do not score.** `calibrate` over all eight segments and then scoring the same A/B mask curves is optimistic. For the separation check, use G-17.
- **The bands are Baseline's error**, built on A/B curves production already smoothed. The strategies chosen per segment differ (Aurora, Dune, Ember), so the bands are a proxy (publish_gate.md §7).

## For notebook 04

Everything it needs comes from this module and the strategies, so it needs no gate code of its own:

| notebook 04 needs | from |
|---|---|
| the anchor and distance of each segment on today's C | `anchor`, `explain` |
| the pooled error table (3a) and a plot of it | `calibrate(...).table` |
| each segment's curve before and after the gate, with zone, flag and blank | `explain` |
| the cutoff sensitivity (4×, 6×, 8×) | `Gated(..., rule=Rule(blank_above=...))` with matching `calibrate(edges=...)` |
| separation: error of published, flagged and blanked cells | `score_zones` on `evaluate(inner, fixtures)` |
| coverage per segment | `coverage` |
| the final recommended curves | `Gated(CHOSEN, bands).estimate(c_evidence(...))` |

`CHOSEN` per segment is whatever notebook 03's decision rows say (borealis and cobalt are Baseline, by D7). The whale with/without figures that publish_gate.md §4 mentions are not in gate reasons, because the gate sees no users (D5, D6); notebook 04 adds them with `ltv.whales` (the rule moved out of notebook 03's helpers, so both notebooks share it).

## Out of scope

- Changing any value, or filling a blank from another source (D1, D3).
- The segments with no anchor: ember's reference curve and the blank fjord, grove and harbor stay as D2 and D3 decide them.
- Per-segment error bands. One pooled curve (D9).
- A cost for a blank in the evaluator.
- Notebook 03 changes, and any SE or standard deviation in `Points`.
