import pandas as pd
import pytest
from stubs import MalformedOn, MutatesEvidence, ValueUpTo, curve_of, fill_na_with

from ltv.evaluate import SCORE_COLUMNS, DuplicateFixtureId, Outcome, evaluate
from ltv.fixtures import scenario_fixture
from ltv.horizons import HORIZONS, vtd_col
from ltv.strategy import ContractError, Rule

VALUE, LAST = 5.0, 30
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


def _fixture(id, fill_value=1000.0):
    return scenario_fixture(_cohort(), _reference(), fill_na_with(fill_value), id=id)


def test_core_contract__ac_7_one_row_per_truth_cell_valued_and_abstained():
    # fill -7.5 makes seg_b's d7 truth (7.5 + -7.5) / 2 == 0, a valued cell
    fixtures = [_fixture("fill_high"), _fixture("fill_zero_mean", -7.5)]

    scores = evaluate(ValueUpTo(VALUE, LAST), fixtures)

    stub_curve = {e.horizon: e for e in curve_of(lambda n: VALUE if n <= LAST else None)}

    assert list(scores.columns) == list(SCORE_COLUMNS)
    keys = list(zip(scores["fixture_id"], scores["segment"], scores["horizon"]))
    expected = [(f.id, segment, n) for f in fixtures for segment, n in f.truth]
    assert sorted(keys) == sorted(expected)
    assert len(keys) == len(set(keys))
    by_id = {f.id: f for f in fixtures}
    for row in scores.itertuples():
        truth, truth_n = by_id[row.fixture_id].truth[(row.segment, row.horizon)]
        assert row.kind == by_id[row.fixture_id].kind
        assert row.strategy == ValueUpTo.name
        assert (row.truth, row.truth_n) == (truth, truth_n)
        assert row.known_ftd_count == sum(
            1 for _, segment, days, _ in USERS if segment == row.segment and days >= row.horizon
        )
        if row.horizon <= LAST:
            assert row.outcome == Outcome.VALUED
            assert (row.estimate, row.source) == (VALUE, stub_curve[row.horizon].source)
            assert row.abs_err == pytest.approx(abs(VALUE - truth))
            if truth == 0:
                assert pd.isna(row.pct_err)
            else:
                assert row.pct_err == pytest.approx(abs(VALUE - truth) / abs(truth))
        else:
            assert row.outcome == Outcome.ABSTAINED
            assert pd.isna(row.estimate) and row.source == stub_curve[row.horizon].source
            assert pd.isna(row.abs_err) and pd.isna(row.pct_err)
    assert ((scores["truth"] == 0) & (scores["outcome"] == Outcome.VALUED)).any()


def test_core_contract__ac_8_malformed_curve_raises_and_returns_no_table():
    # seg_a's curve is well-formed and scored first, so a check of only the first
    # curve, or a run that returns the rows scored so far, would not raise here
    strategy = MalformedOn("seg_b")
    scores = None

    with pytest.raises(ContractError) as err:
        scores = evaluate(strategy, [_fixture("f")])

    assert err.value.rule == Rule.HORIZONS
    assert scores is None
    assert sorted(strategy.calls) == ["seg_a", "seg_b"]


def test_core_contract__ac_9_in_place_changes_to_evidence_reach_no_other_call():
    cohort, reference = _cohort(), _reference()
    fixture = scenario_fixture(cohort, reference, fill_na_with(1000.0), id="f")
    strategy = MutatesEvidence()

    evaluate(strategy, [fixture])

    assert len(strategy.seen) == 2  # seg_a, then seg_b
    for seen in strategy.seen:
        pd.testing.assert_frame_equal(seen, _cohort())
    pd.testing.assert_frame_equal(fixture.known.cohort, _cohort())
    pd.testing.assert_frame_equal(fixture.known.reference, _reference())
    pd.testing.assert_frame_equal(cohort, _cohort())
    pd.testing.assert_frame_equal(reference, _reference())


def test_core_hardening_reference_copied_per_call():
    fixture = scenario_fixture(_cohort(), _reference(), fill_na_with(1000.0), id="f")
    strategy = MutatesEvidence()

    evaluate(strategy, [fixture])

    assert len(strategy.seen_reference) == 2  # seg_a, then seg_b
    for seen in strategy.seen_reference:
        pd.testing.assert_frame_equal(seen, _reference())


def test_duplicate_fixture_ids_are_rejected_before_any_strategy_call():
    strategy = MalformedOn("none")  # records every segment it is asked for
    fixtures = (f for f in [_fixture("a"), _fixture("b"), _fixture("a"), _fixture("b")])

    with pytest.raises(DuplicateFixtureId) as err:
        evaluate(strategy, fixtures)

    assert err.value.ids == ["a", "b"]
    assert strategy.calls == []
