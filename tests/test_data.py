import math

import pandas as pd
import pytest

from ltv.data import SourceDataError, load_cohort
from ltv.horizons import HORIZONS


def _source_row(user_id, days_observed, **overrides):
    row = {"user_id": user_id, "segment": "segment_test", "days_observed": days_observed}
    row.update({f"vtd_d{n}": float(n) for n in HORIZONS})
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


def test_core_contract__ac_2_real_market_c_counts_and_mask_invariant():
    cohort = load_cohort()

    aurora = cohort[cohort["segment"] == "segment_aurora"]
    assert aurora["vtd_d7"].notna().sum() == 6188
    assert aurora["vtd_d180"].notna().sum() == 615
    assert aurora["vtd_d210"].notna().sum() == 0
    for n in HORIZONS:
        is_na = cohort[f"vtd_d{n}"].isna()
        immature = cohort["days_observed"] < n
        assert (is_na == immature).all(), f"vtd_d{n}"


def test_core_contract__ac_3_null_mature_cell_raises(tmp_path):
    path = _write(tmp_path, [_source_row("u7", 60, vtd_d30=math.nan)])

    with pytest.raises(SourceDataError) as err:
        load_cohort(path)

    assert "u7" in str(err.value)
    assert "vtd_d30" in str(err.value)
