import math

import pandas as pd
import pytest

from ltv.data import (
    COHORT_PATH,
    CohortError,
    CohortRule,
    SourceDataError,
    check_cohort,
    load_cohort,
    load_reference,
)
from ltv.horizons import HORIZONS, vtd_col

needs_real_data = pytest.mark.skipif(
    not COHORT_PATH.exists(),
    reason="needs data/market_c_user_level.parquet (see data/README.md)",
)


def _source_row(user_id, days_observed, **overrides):
    row = {"user_id": user_id, "segment": "segment_test", "days_observed": days_observed}
    row.update({vtd_col(n): float(n) for n in HORIZONS})
    row.update(overrides)
    return row


def _write(tmp_path, rows):
    path = tmp_path / "source.parquet"
    pd.DataFrame(rows).to_parquet(path)
    return path


def test_core_contract__ac_1_immature_cell_is_masked_mature_kept(tmp_path):
    path = _write(tmp_path, [_source_row("u1", 30, vtd_d30=12.5, vtd_d60=99.0)])

    cohort = load_cohort(path)

    row = cohort.set_index("user_id").loc["u1"]
    assert row["vtd_d30"] == 12.5
    assert pd.isna(row["vtd_d60"])


@needs_real_data
def test_core_contract__ac_2_real_market_c_counts_and_mask_invariant():
    cohort = load_cohort()

    aurora = cohort[cohort["segment"] == "segment_aurora"]
    assert aurora["vtd_d7"].notna().sum() == 6188
    assert aurora["vtd_d180"].notna().sum() == 615
    assert aurora["vtd_d210"].notna().sum() == 0
    for n in HORIZONS:
        is_na = cohort[vtd_col(n)].isna()
        immature = cohort["days_observed"] < n
        assert (is_na == immature).all(), vtd_col(n)


def test_core_contract__ac_3_null_mature_cell_raises(tmp_path):
    path = _write(tmp_path, [_source_row("u7", 60, vtd_d30=math.nan)])

    with pytest.raises(SourceDataError) as err:
        load_cohort(path)

    assert "u7" in str(err.value)
    assert "vtd_d30" in str(err.value)


def test_load_reference_returns_frame_unchanged(tmp_path):
    src = pd.DataFrame(
        {"market": ["A", "B"], "segment": ["s1", "s9"], "horizon": [7, 7], "vtd": [1.0, 2.0]}
    )
    path = tmp_path / "ref.parquet"
    src.to_parquet(path)

    pd.testing.assert_frame_equal(load_reference(path), src)


def test_load_cohort_rejects_duplicated_user_id(tmp_path):
    path = _write(tmp_path, [_source_row("u1", 30), _source_row("u2", 30), _source_row("u2", 40)])

    with pytest.raises(SourceDataError, match="u2"):
        load_cohort(path)


@pytest.mark.parametrize(
    "days_observed",
    [None, -1, 30.5, "30"],
    ids=["null", "negative", "not_an_integer", "string"],
)
def test_load_cohort_rejects_bad_days_observed(tmp_path, days_observed):
    path = _write(tmp_path, [_source_row("u9", days_observed)])

    with pytest.raises(SourceDataError, match="u9"):
        load_cohort(path)


def test_load_cohort_accepts_whole_float_days_observed_as_int(tmp_path):
    path = _write(tmp_path, [_source_row("u1", 30.0)])

    cohort = load_cohort(path)

    assert cohort["days_observed"].dtype == "int64"
    assert cohort.loc[0, "days_observed"] == 30


def test_check_cohort_accepts_a_loaded_cohort_and_rejects_missing_columns(tmp_path):
    cohort = load_cohort(_write(tmp_path, [_source_row("u1", 30), _source_row("u2", 400)]))
    check_cohort(cohort)

    with pytest.raises(CohortError) as err:
        check_cohort(cohort.drop(columns=[vtd_col(90)]))

    assert err.value.rule == CohortRule.COLUMNS
