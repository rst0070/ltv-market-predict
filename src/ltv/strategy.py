"""The strategy contract: HorizonEstimate, Curve, Strategy, check_curve."""

import math
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import StrEnum
from numbers import Real
from typing import Literal, get_args

from ltv.evidence import Evidence
from ltv.horizons import HORIZONS

Source = Literal["observed", "c_extrapolated", "reference", "combined", "unavailable"]


SOURCES = frozenset(get_args(Source))


class Rule(StrEnum):
    """The curve rules check_curve enforces. ContractError.rule is one of these."""

    HORIZONS = "horizons"  # 17 horizons, in HORIZONS order
    SOURCE = "source"  # source is one of the five Source values
    VALUE_TYPE = "value_type"  # value is None or a real number (not bool, not str)
    UNAVAILABLE = "unavailable"  # value is None exactly when source == "unavailable"
    REASON = "reason"  # reason is a non-blank str
    NAN = "nan"  # value is not NaN
    INF = "inf"  # value is finite


class ContractError(ValueError):
    """A curve breaks the strategy contract. `rule` names the first violated Rule."""

    def __init__(self, rule: Rule, message: str):
        super().__init__(f"{rule}: {message}")
        self.rule = rule


@dataclass(frozen=True)
class HorizonEstimate:
    horizon: int
    value: float | None
    source: Source
    reason: str


Curve = tuple[HorizonEstimate, ...]


class Strategy(ABC):
    """Estimates one segment's curve from its Evidence. Deterministic, and keeps no
    state between calls."""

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
    def estimate(self, evidence: Evidence) -> Curve: ...


def check_curve(curve: Curve) -> None:
    """Raise ContractError naming the first violated rule (B-2)."""
    horizons = tuple(e.horizon for e in curve)
    if horizons != HORIZONS:
        raise ContractError(Rule.HORIZONS, f"expected {HORIZONS}, got {horizons}")
    for e in curve:
        at = f"at horizon {e.horizon}"
        if e.source not in SOURCES:
            raise ContractError(Rule.SOURCE, f"{at}, source {e.source!r} is not one of {sorted(SOURCES)}")
        if e.value is not None and (isinstance(e.value, bool) or not isinstance(e.value, Real)):
            raise ContractError(Rule.VALUE_TYPE, f"{at}, value {e.value!r} is not None or a real number")
        if (e.value is None) != (e.source == "unavailable"):
            raise ContractError(
                Rule.UNAVAILABLE,
                f"{at}, value must be None exactly when source is 'unavailable' "
                f"(value={e.value!r}, source={e.source!r})",
            )
        if not isinstance(e.reason, str) or not e.reason.strip():
            raise ContractError(Rule.REASON, f"{at}, reason {e.reason!r} is empty or not a str")
        if e.value is not None and math.isnan(e.value):
            raise ContractError(Rule.NAN, f"{at}, value is NaN")
        if e.value is not None and math.isinf(e.value):
            raise ContractError(Rule.INF, f"{at}, value is {e.value}")
