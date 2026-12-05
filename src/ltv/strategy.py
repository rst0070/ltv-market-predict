"""The strategy contract: HorizonEstimate, Curve, Strategy, check_curve."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Literal

from ltv.evidence import Evidence

Source = Literal["observed", "c_extrapolated", "reference", "combined", "unavailable"]


class ContractError(ValueError):
    """A curve breaks the strategy contract."""


@dataclass(frozen=True)
class HorizonEstimate:
    horizon: int
    value: float | None
    source: Source
    reason: str


Curve = tuple[HorizonEstimate, ...]


class Strategy(ABC):
    """Estimates one segment's curve. Deterministic, and keeps no state between calls."""

    name: str

    @abstractmethod
    def estimate(self, evidence: Evidence, segment: str) -> Curve: ...


def check_curve(curve: Curve) -> None:
    """Raise ContractError naming the first violated rule (B-2)."""
