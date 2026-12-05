import math
from dataclasses import replace

import pytest

from ltv.horizons import HORIZONS
from ltv.strategy import ContractError, HorizonEstimate, Strategy, check_curve


def _curve():
    return tuple(
        HorizonEstimate(horizon=n, value=float(n), source="observed", reason="mean of matured users")
        for n in HORIZONS
    )


def _with(i, **changes):
    curve = list(_curve())
    curve[i] = replace(curve[i], **changes)
    return tuple(curve)


def test_core_contract__ac_4_check_curve_rejects_each_broken_rule_and_passes_a_good_curve():
    check_curve(_curve())
    check_curve(_with(16, value=None, source="unavailable"))

    cases = [
        (_curve()[:16], "horizons"),
        (_curve()[::-1], "horizons"),
        (_with(3, value=None, source="reference"), "unavailable"),
        (_with(4, value=1.0, source="unavailable"), "unavailable"),
        (_with(5, reason=""), "reason"),
        (_with(7, value=math.nan), "NaN"),
    ]
    for curve, rule in cases:
        with pytest.raises(ContractError, match=rule):
            check_curve(curve)


def test_check_curve_rejects_a_whitespace_only_reason():
    with pytest.raises(ContractError, match="reason"):
        check_curve(_with(5, reason="   "))


def test_concrete_strategy_must_set_a_non_empty_name():
    class Named(Strategy):
        name = "named"

        def estimate(self, evidence, segment):
            return _curve()

    assert Named().name == "named"

    class StillAbstract(Strategy):  # no estimate yet, so no name needed
        pass

    for bad in ({}, {"name": ""}, {"name": "   "}):
        with pytest.raises(TypeError, match="name"):
            type("Unnamed", (StillAbstract,), {"estimate": lambda self, e, s: _curve(), **bad})
