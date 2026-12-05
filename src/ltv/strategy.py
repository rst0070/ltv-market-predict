"""The strategy contract: HorizonEstimate, Curve, Strategy, check_curve."""

import math
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Literal

from ltv.evidence import Evidence
from ltv.horizons import HORIZONS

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

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        still_abstract = any(
            getattr(getattr(cls, m, None), "__isabstractmethod__", False)
            for m in Strategy.__abstractmethods__
        )
        name = getattr(cls, "name", None)
        if not still_abstract and not (isinstance(name, str) and name.strip()):
            raise TypeError(f"{cls.__qualname__} must set a non-empty str class attribute 'name'")

    @abstractmethod
    def estimate(self, evidence: Evidence, segment: str) -> Curve: ...


def check_curve(curve: Curve) -> None:
    """Raise ContractError naming the first violated rule (B-2)."""
    horizons = tuple(e.horizon for e in curve)
    if horizons != HORIZONS:
        raise ContractError(f"horizons: expected {HORIZONS}, got {horizons}")
    for e in curve:
        if (e.value is None) != (e.source == "unavailable"):
            raise ContractError(
                f"unavailable: at horizon {e.horizon}, value is None exactly when "
                f"source is 'unavailable' (value={e.value!r}, source={e.source!r})"
            )
        if not e.reason.strip():
            raise ContractError(f"reason: empty reason at horizon {e.horizon}")
        if e.value is not None and math.isnan(e.value):
            raise ContractError(f"NaN: value is NaN at horizon {e.horizon}")
