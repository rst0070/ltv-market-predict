"""Baseline: the production methodology as a Strategy. Stub until green."""

from ltv.evidence import Evidence
from ltv.horizons import HORIZONS
from ltv.strategy import Curve, HorizonEstimate, Strategy


class Baseline(Strategy):
    name = "baseline"

    def __init__(self, min_ftd: int = 500, min_points: int = 4):
        self.min_ftd, self.min_points = min_ftd, min_points

    def estimate(self, evidence: Evidence, segment: str) -> Curve:
        return tuple(HorizonEstimate(n, None, "unavailable", "stub") for n in HORIZONS)
