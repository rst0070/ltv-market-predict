import math
from dataclasses import replace

import pytest

from ltv.horizons import HORIZONS
from ltv.strategy import ContractError, HorizonEstimate, Rule, Strategy, check_curve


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
        (_curve()[:16], Rule.HORIZONS),
        (_curve()[::-1], Rule.HORIZONS),
        (_with(3, value=None, source="reference"), Rule.UNAVAILABLE),
        (_with(4, value=1.0, source="unavailable"), Rule.UNAVAILABLE),
        (_with(5, reason=""), Rule.REASON),
        (_with(7, value=math.nan), Rule.NAN),
    ]
    for curve, rule in cases:
        with pytest.raises(ContractError) as err:
            check_curve(curve)
        assert err.value.rule == rule


@pytest.mark.parametrize(
    "changes, rule",
    [
        ({"reason": "   "}, Rule.REASON),
        ({"source": "bogus"}, Rule.SOURCE),
        ({"value": "1.0"}, Rule.VALUE_TYPE),
        ({"value": True}, Rule.VALUE_TYPE),
        ({"value": math.inf}, Rule.INF),
        ({"value": -math.inf}, Rule.INF),
    ],
)
def test_check_curve_rejects_each_extra_rule(changes, rule):
    with pytest.raises(ContractError) as err:
        check_curve(_with(5, **changes))
    assert err.value.rule == rule
    assert str(err.value).startswith(f"{rule}: at horizon {HORIZONS[5]}")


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
