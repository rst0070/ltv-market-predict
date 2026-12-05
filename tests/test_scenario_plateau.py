"""Plateau: every hidden cell holds the user's last observed value, or 0 (B-3)."""

import numpy as np
import pandas as pd

from ltv.horizons import HORIZONS, vtd_col
from ltv.scenario.plateau import Plateau


def test_scenario_fills__ac_4():
    rows = []
    for user_id, days in (("seen", 45), ("new", 3)):
        row = {"user_id": user_id, "segment": "seg_a", "days_observed": days}
        row.update({vtd_col(n): (n / 40 * 12.5 if n <= days else float("nan")) for n in HORIZONS})
        rows.append(row)
    users = pd.DataFrame(rows)
    assert users.loc[0, "vtd_d40"] == 12.5

    out = Plateau().fill(users.copy(), np.random.default_rng(0))

    known = [vtd_col(n) for n in HORIZONS if n <= 45]
    hidden = [vtd_col(n) for n in HORIZONS if n >= 50]
    assert out.loc[0, known].tolist() == users.loc[0, known].tolist()
    assert out.loc[0, hidden].tolist() == [12.5] * len(hidden)
    assert out.loc[1, [vtd_col(n) for n in HORIZONS]].tolist() == [0.0] * len(HORIZONS)
