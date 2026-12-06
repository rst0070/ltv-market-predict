"""The strategy chosen for each Market C segment (notebook 03's decisions, docs/decisions.md).

One source for notebook 04 (which applies the publish gate and writes the final CSV) and
for market_c_vtd.ipynb (which shows it). ROUTE names how each curve's values are made.
"""

from ltv.strategies.aurora import Aurora
from ltv.strategies.baseline import Baseline
from ltv.strategies.dune import Dune
from ltv.strategies.ember import Ember
from ltv.strategy import Strategy

C_SEGMENTS = tuple(f"segment_{s}" for s in ("aurora", "borealis", "cobalt", "dune", "ember", "fjord", "grove", "harbor"))

CHOSEN: dict[str, Strategy] = {
    "segment_aurora": Aurora(),      # candidate accepted (D7): C backtest 0.44 -> 0.11, A/B within +0.05; D6 same-user chain rejected: 0.11 -> 0.10 (D360 would be 52.89)
    "segment_borealis": Baseline(),  # Borealis rejected (D7): C backtest gain under MIN_GAIN_C; D6 same-user chain rejected: 1.14 unchanged (D360 would be 12.26)
    "segment_cobalt": Baseline(),    # Cobalt rejected (D7): C backtest gain under MIN_GAIN_C; line kept (D1); D6 same-user chain rejected: 2.86 -> 2.76 (D360 would be 20.65)
    "segment_dune": Dune(),          # candidate accepted (D7); follows A's shape (D4); D6 same-user chain rejected: 0.19 -> 0.21
    "segment_ember": Ember(),        # reference-only, mean of A and B (D2, D8a)
    "segment_fjord": Baseline(),     # all 17 blank: one market only (D2, D3)
    "segment_grove": Baseline(),     # all 17 blank: no usable evidence (D3)
    "segment_harbor": Baseline(),    # all 17 blank: one market only (D2, D3)
}

ROUTE: dict[str, str] = {
    "segment_aurora": "C history, then A's growth capped by the trend",
    "segment_borealis": "C history, then the trend",
    "segment_cobalt": "C history, then the trend",
    "segment_dune": "C history, then A's growth capped by the trend",
    "segment_ember": "reference: mean of A and B",
    "segment_fjord": "no value",
    "segment_grove": "no value",
    "segment_harbor": "no value",
}
