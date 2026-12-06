"""Stub strategies and small frames for exercising the harness. No real logic."""

import pandas as pd

from ltv.horizons import HORIZONS, vtd_col
from ltv.strategy import HorizonEstimate, Strategy


def curve_of(value_at) -> tuple[HorizonEstimate, ...]:
    """A curve with value_at(n) at every horizon; None becomes an abstention."""
    return tuple(
        HorizonEstimate(n, v, "unavailable" if v is None else "observed", "stub")
        for n in HORIZONS
        for v in [value_at(n)]
    )


class ValueUpTo(Strategy):
    """Values every horizon up to `last` with `value`, and abstains after it."""

    name = "stub_value_up_to"

    def __init__(self, value: float, last: int):
        self.value, self.last = value, last

    def estimate(self, evidence):
        return curve_of(lambda n: self.value if n <= self.last else None)


class MalformedOn(Strategy):
    """Returns a well-formed curve, except on `segment`, where the last horizon is
    missing. Records the segments it was asked for."""

    name = "stub_malformed_on"

    def __init__(self, segment: str):
        self.segment = segment
        self.calls: list[str] = []

    def estimate(self, evidence):
        self.calls.append(evidence.segment)
        curve = curve_of(lambda n: 1.0)
        return curve[:-1] if evidence.segment == self.segment else curve


class MutatesEvidence(Strategy):
    """Records a copy of the reference it was given, then changes it in place."""

    name = "stub_mutates_evidence"

    def __init__(self):
        self.seen_reference: list[pd.DataFrame] = []

    def estimate(self, evidence):
        self.seen_reference.append(evidence.reference.copy())
        evidence.reference["vtd"] = -1.0
        return curve_of(lambda n: 1.0)


def cohort_of(users) -> pd.DataFrame:
    """A Cohort from (user_id, segment, days_observed, base); vtd_dN = base + N when observed."""
    rows = []
    for user_id, segment, days, base in users:
        row = {"user_id": user_id, "segment": segment, "days_observed": days}
        row.update({vtd_col(n): (base + n if days >= n else float("nan")) for n in HORIZONS})
        rows.append(row)
    frame = pd.DataFrame(rows)
    frame["days_observed"] = frame["days_observed"].astype("int64")
    return frame


def reference_curve(market, segment, value_types, counts, values=None) -> pd.DataFrame:
    """One A/B curve. value_types[i] is the type at HORIZONS[i] (None = no value);
    vtd defaults to the horizon itself."""
    values = values or [float(n) for n in HORIZONS]
    return pd.DataFrame(
        {
            "market": market,
            "segment": segment,
            "horizon_days": list(HORIZONS),
            "ftd_count": pd.array(counts, dtype="Int64"),
            "vtd": [None if t is None else v for t, v in zip(value_types, values)],
            "value_type": list(value_types),
        }
    )
