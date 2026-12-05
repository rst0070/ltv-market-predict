import pandas as pd
import pytest
from stubs import VTD_COLS, fill_and_change, fill_but_leave, fill_na_with

from ltv.data import CohortError, CohortRule
from ltv.fixtures import Change, KnownCellModified, scenario_fixture
from ltv.horizons import HORIZONS, vtd_col

FILL = 1000.0
# user_id, segment, days_observed, base: vtd_dN = base + N when observed
USERS = [
    ("u1", "seg_a", 365, 1.0),
    ("u2", "seg_a", 45, -3.0),
    ("u3", "seg_a", 7, 10.0),
    ("u4", "seg_b", 100, 0.5),
    ("u5", "seg_b", 0, 2.0),
]


def _cohort():
    rows = []
    for user_id, segment, days, base in USERS:
        row = {"user_id": user_id, "segment": segment, "days_observed": days}
        row.update({vtd_col(n): (base + n if days >= n else float("nan")) for n in HORIZONS})
        rows.append(row)
    return pd.DataFrame(rows)


def _reference():
    return pd.DataFrame({"market": ["A"], "segment": ["seg_a"], "horizon": [7], "vtd": [1.0]})


def test_core_contract__ac_5_known_is_input_and_truth_is_mean_over_filled_users():
    cohort = _cohort()

    fixture = scenario_fixture(cohort, _reference(), fill_na_with(FILL), id="all_fill")

    assert fixture.id == "all_fill"
    assert fixture.kind == "scenario"
    pd.testing.assert_frame_equal(fixture.known.cohort, _cohort())
    pd.testing.assert_frame_equal(fixture.known.reference, _reference())

    expected = {}
    for segment in ("seg_a", "seg_b"):
        users = [u for u in USERS if u[1] == segment]
        for n in HORIZONS:
            values = [base + n if days >= n else FILL for _, _, days, base in users]
            expected[(segment, n)] = (sum(values) / len(values), len(values))
    assert set(fixture.truth) == set(expected)
    for cell, (mean, count) in expected.items():
        got_mean, got_count = fixture.truth[cell]
        assert got_mean == pytest.approx(mean), cell
        assert got_count == count, cell


@pytest.mark.parametrize(
    "fill, change, user_id, horizon",
    [
        (fill_and_change("u2", 30, 99.0), Change.MODIFIED, "u2", 30),
        (fill_but_leave("u4", 120), Change.UNFILLED, "u4", 120),
    ],
)
def test_core_contract__ac_6_fill_that_touches_a_known_cell_or_leaves_na_raises(
    fill, change, user_id, horizon
):
    with pytest.raises(KnownCellModified) as err:
        scenario_fixture(_cohort(), _reference(), fill, id="bad")

    assert err.value.change == change
    assert err.value.user_id == user_id
    assert err.value.horizon == horizon
    assert err.value.column == vtd_col(horizon)


def test_fill_that_changes_a_non_vtd_column_raises():
    def move_segment(cohort):
        out = fill_na_with(FILL)(cohort)
        out.loc[out["user_id"] == "u3", "segment"] = "seg_b"
        return out

    with pytest.raises(KnownCellModified) as err:
        scenario_fixture(_cohort(), _reference(), move_segment, id="bad")

    assert err.value.change == Change.MODIFIED
    assert (err.value.user_id, err.value.column, err.value.horizon) == ("u3", "segment", None)


@pytest.mark.parametrize(
    "reshape",
    [
        lambda out: out.iloc[:-1],
        lambda out: out.iloc[::-1],
        lambda out: out.drop(columns=["vtd_d360"]),
        lambda out: out.assign(extra=1.0),
    ],
)
def test_fill_that_changes_rows_or_columns_raises(reshape):
    def fill(cohort):
        return reshape(fill_na_with(FILL)(cohort))

    with pytest.raises(KnownCellModified) as err:
        scenario_fixture(_cohort(), _reference(), fill, id="bad")

    assert err.value.change == Change.SHAPE


def test_fill_that_mutates_its_input_does_not_reach_known():
    def mutate_in_place(cohort):
        cohort[vtd_col(360)] = cohort[vtd_col(360)].fillna(FILL)
        return fill_na_with(FILL)(cohort)

    cohort = _cohort()
    fixture = scenario_fixture(cohort, _reference(), mutate_in_place, id="mutating")

    pd.testing.assert_frame_equal(cohort, _cohort())
    pd.testing.assert_frame_equal(fixture.known.cohort, _cohort())


def test_changing_the_input_cohort_after_the_build_does_not_change_the_fixture():
    cohort, reference = _cohort(), _reference()
    fixture = scenario_fixture(cohort, reference, fill_na_with(FILL), id="snapshot")
    truth_before = dict(fixture.truth)

    cohort.loc[0, vtd_col(7)] = -999.0
    reference.loc[0, "vtd"] = -999.0

    pd.testing.assert_frame_equal(fixture.known.cohort, _cohort())
    pd.testing.assert_frame_equal(fixture.known.reference, _reference())
    assert dict(fixture.truth) == truth_before
    with pytest.raises(TypeError):
        fixture.truth[("seg_a", 7)] = (0.0, 0)


def test_shape_error_message_says_what_differed():
    def drop_column(cohort):
        return fill_na_with(FILL)(cohort).drop(columns=[vtd_col(360)])

    with pytest.raises(KnownCellModified) as err:
        scenario_fixture(_cohort(), _reference(), drop_column, id="bad")

    assert err.value.change == Change.SHAPE
    assert vtd_col(360) in str(err.value)
    assert "None" not in str(err.value)


@pytest.mark.parametrize(
    "user_id, horizon, value, rule",
    [
        ("u3", 60, 5.0, CohortRule.IMMATURE_VALUE),  # days_observed 7: unmasked cell
        ("u1", 30, float("nan"), CohortRule.MATURE_NA),  # days_observed 365
    ],
)
def test_input_cohort_that_breaks_the_cohort_invariant_is_rejected_before_the_fill(
    user_id, horizon, value, rule
):
    cohort = _cohort()
    cohort.loc[cohort["user_id"] == user_id, vtd_col(horizon)] = value
    calls = []

    def fill(frame):
        calls.append(frame)
        return fill_na_with(FILL)(frame)

    with pytest.raises(CohortError) as err:
        scenario_fixture(cohort, _reference(), fill, id="bad")

    assert err.value.rule == rule
    assert (err.value.user_id, err.value.horizon) == (user_id, horizon)
    assert calls == []


def test_fill_that_writes_an_infinite_value_raises():
    for value in (float("inf"), float("-inf")):
        with pytest.raises(KnownCellModified) as err:
            scenario_fixture(_cohort(), _reference(), fill_and_change("u3", 60, value), id="bad")

        assert err.value.change == Change.NONFINITE
        assert (err.value.user_id, err.value.column, err.value.horizon) == ("u3", vtd_col(60), 60)


def test_core_hardening__ac_5_na_segment_is_rejected_before_the_fill():
    cohort = _cohort()
    cohort.loc[cohort["user_id"] == "u4", "segment"] = None
    calls = []

    def fill(frame):
        calls.append(frame)
        return fill_na_with(FILL)(frame)

    with pytest.raises(CohortError) as err:
        scenario_fixture(cohort, _reference(), fill, id="bad")

    assert err.value.rule == CohortRule.SEGMENT
    assert (err.value.user_id, err.value.horizon) == ("u4", None)
    assert calls == []


def _as_dtype(fill, dtype):
    def wrapped(frame):
        out = fill(frame)
        out[VTD_COLS] = out[VTD_COLS].astype(dtype)
        return out

    return wrapped


@pytest.mark.parametrize("dtype", ["Float64", "float64"])
def test_core_hardening__ac_6_fill_that_blanks_a_known_cell_raises(dtype):
    for blank in (pd.NA, float("nan")):

        def blanking(frame, blank=blank):
            out = _as_dtype(fill_na_with(FILL), dtype)(frame)
            out.loc[out["user_id"] == "u1", vtd_col(90)] = blank
            return out

        with pytest.raises(KnownCellModified) as err:
            scenario_fixture(_cohort(), _reference(), blanking, id="bad")

        assert err.value.change == Change.MODIFIED
        assert (err.value.user_id, err.value.column, err.value.horizon) == ("u1", vtd_col(90), 90)

    fixture = scenario_fixture(_cohort(), _reference(), _as_dtype(fill_na_with(FILL), dtype), id="ok")
    assert len(fixture.truth) == 2 * len(HORIZONS)
