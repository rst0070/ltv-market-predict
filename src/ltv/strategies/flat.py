"""Flat: the "do nothing" reference. The curve stops growing after its last reliable point.

Reliable points (>= min_ftd users) get Baseline's running max; every later horizon
carries the last reliable value forward. No reliable point means every horizon is
unavailable. A strategy that cannot beat Flat adds nothing over this simplest guess.
"""

from ltv.evidence import Evidence
from ltv.horizons import HORIZONS
from ltv.strategies.baseline import _positive_int
from ltv.strategy import Curve, HorizonEstimate, Strategy


class Flat(Strategy):
    name = "flat"

    def __init__(self, min_ftd: int = 500):
        self.min_ftd = _positive_int("min_ftd", min_ftd)

    def estimate(self, evidence: Evidence) -> Curve:
        out, last, last_n = [], None, None
        for n, count, mean in zip(HORIZONS, evidence.target.ftd_count, evidence.target.mean):
            if count >= self.min_ftd:
                last = mean if last is None else max(last, mean)
                last_n = n
                out.append(HorizonEstimate(n, last, "observed", f"running max of reliable means; {count} FTDs"))
            elif last is None:
                reason = f"{count} FTDs < min_ftd {self.min_ftd}, and no earlier reliable point"
                out.append(HorizonEstimate(n, None, "unavailable", reason))
            else:
                reason = f"{count} FTDs < min_ftd {self.min_ftd}; flat from D{last_n}"
                out.append(HorizonEstimate(n, last, "c_extrapolated", reason))
        return tuple(out)
