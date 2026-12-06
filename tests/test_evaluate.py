import pandas as pd
import pytest
from stubs import MalformedOn, MutatesEvidence, ValueUpTo, cohort_of, curve_of, reference_curve

from ltv.evaluate import SCORE_COLUMNS, DuplicateFixtureId, Outcome, evaluate
from ltv.fixtures import ab_mask_fixture, backtest_fixture
from ltv.horizons import HORIZONS
from ltv.strategy import ContractError, Rule

VALUE, LAST = 5.0, 90
# user_id, segment, days_observed, base: vtd_dN = base + N when observed
USERS = [
    ("u1", "seg_a", 365, 1.0),
    ("u2", "seg_a", 45, -3.0),
    ("u3", "seg_a", 7, 10.0),
    ("u4", "seg_b", 100, -90.0),  # vtd_d90 == 0: a zero truth
    ("u5", "seg_b", 0, 2.0),
]
REFERENCE = reference_curve("A", "seg_a", ["observed"] * 17, [1000] * 17)


def _backtest(k, id=None):
    # truth_min_ftd=1: truth is every horizon a user reached only after the shift
    return backtest_fixture(cohort_of(USERS), REFERENCE, k=k, truth_min_ftd=1, id=id)


def test_two_tests__b6_one_row_per_truth_cell_valued_and_abstained():
    fixtures = [_backtest(30), _backtest(60), ab_mask_fixture(REFERENCE, "A", "seg_a", last_known=60)]

    scores = evaluate(ValueUpTo(VALUE, LAST), fixtures)

    assert list(scores.columns) == list(SCORE_COLUMNS)
    keys = list(zip(scores["fixture_id"], scores["segment"], scores["horizon"]))
    assert keys == [(f.id, s, n) for f in fixtures for s, n in sorted(f.truth)]
    assert set(scores["kind"]) == {"backtest", "ab_mask"}
    stub = {e.horizon: e for e in curve_of(lambda n: VALUE if n <= LAST else None)}
    by_id = {f.id: f for f in fixtures}
    for row in scores.itertuples():
        fixture = by_id[row.fixture_id]
        truth, truth_n = fixture.truth[(row.segment, row.horizon)]
        assert row.kind == fixture.kind and row.strategy == ValueUpTo.name
        assert (row.truth, row.truth_n) == (truth, truth_n)
        known = dict(zip(HORIZONS, fixture.known[row.segment].target.ftd_count))
        assert row.known_ftd_count == known[row.horizon]
        assert row.source == stub[row.horizon].source
        if row.horizon <= LAST:
            assert row.outcome == Outcome.VALUED and row.estimate == VALUE
            assert row.abs_err == pytest.approx(abs(VALUE - truth))
            if truth == 0:
                assert pd.isna(row.pct_err)
            else:
                assert row.pct_err == pytest.approx(abs(VALUE - truth) / abs(truth))
        else:
            assert row.outcome == Outcome.ABSTAINED
            assert pd.isna(row.estimate) and pd.isna(row.abs_err) and pd.isna(row.pct_err)
    assert ((scores["truth"] == 0) & (scores["outcome"] == Outcome.VALUED)).any()
    assert (scores["outcome"] == Outcome.ABSTAINED).any()


def test_two_tests__b6_hidden_horizons_only():
    # k=30: seg_a's u1 drops from 365 to 335 days, so only D360 is hidden; seg_b's u4
    # drops from 100 to 70, so only D90 is hidden.
    scores = evaluate(ValueUpTo(VALUE, LAST), [_backtest(30)])
    assert list(zip(scores["segment"], scores["horizon"])) == [("seg_a", 360), ("seg_b", 90)]
    assert (scores["known_ftd_count"] == 0).all()


def test_malformed_curve_raises_and_returns_no_table():
    strategy = MalformedOn("seg_b")  # seg_a is scored first and is well-formed
    scores = None

    with pytest.raises(ContractError) as err:
        scores = evaluate(strategy, [_backtest(30)])

    assert err.value.rule == Rule.HORIZONS
    assert scores is None
    assert strategy.calls == ["seg_a", "seg_b"]


def test_in_place_changes_to_evidence_reach_no_other_call():
    fixture = _backtest(30)
    strategy = MutatesEvidence()

    evaluate(strategy, [fixture])

    assert len(strategy.seen_reference) == 2  # seg_a, then seg_b
    for seen in strategy.seen_reference:
        pd.testing.assert_frame_equal(seen, REFERENCE)
    for evidence in fixture.known.values():
        pd.testing.assert_frame_equal(evidence.reference, REFERENCE)


def test_duplicate_fixture_ids_are_rejected_before_any_strategy_call():
    strategy = MalformedOn("none")
    fixtures = (f for f in [_backtest(30, "a"), _backtest(60, "b"), _backtest(30, "a"), _backtest(60, "b")])

    with pytest.raises(DuplicateFixtureId) as err:
        evaluate(strategy, fixtures)

    assert err.value.ids == ["a", "b"]
    assert strategy.calls == []
