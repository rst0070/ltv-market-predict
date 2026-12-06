import pytest

from ltv.evidence import Evidence, Points
from ltv.horizons import HORIZONS
from ltv.strategies.flat import Flat
from ltv.strategy import check_curve


def _evidence(counts, means):
    pad = len(HORIZONS) - len(counts)
    return Evidence("s", Points(tuple(counts) + (0,) * pad, tuple(means) + (None,) * pad), None)


def test_flat_carries_the_last_reliable_value_forward():
    curve = Flat().estimate(_evidence([600, 600, 600, 600, 100], [1.0, 3.0, 2.0, 2.5, 9.0]))
    check_curve(curve)

    assert [e.source for e in curve[:4]] == ["observed"] * 4
    assert [e.value for e in curve[:4]] == [1.0, 3.0, 3.0, 3.0]  # running max, as in Baseline
    assert all(e.source == "c_extrapolated" and e.value == 3.0 for e in curve[4:])
    assert "D30" in curve[4].reason and "100 FTDs" in curve[4].reason


def test_flat_abstains_without_a_reliable_point():
    curve = Flat().estimate(_evidence([400, 300], [1.0, 2.0]))
    check_curve(curve)
    assert all(e.value is None and e.source == "unavailable" for e in curve)


def test_flat_threshold_is_a_parameter():
    curve = Flat(min_ftd=300).estimate(_evidence([400, 300], [1.0, 2.0]))
    assert [e.value for e in curve[:3]] == [1.0, 2.0, 2.0]
    with pytest.raises(ValueError, match="min_ftd"):
        Flat(min_ftd=0)
