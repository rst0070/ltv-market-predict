"""ltv.report: the tables market_c_vtd.ipynb shows (docs/specs/final_notebook.md)."""

import pandas as pd
import pytest

from ltv.chosen import C_SEGMENTS, CHOSEN, ROUTE
from ltv.evidence import cohort_points
from ltv.horizons import HORIZONS
from ltv.report import CSV_PATH, Report, short, span


@pytest.fixture(scope="module")
def R():
    return Report.load()


def test_chosen_and_route_cover_the_eight_segments():
    assert set(CHOSEN) == set(ROUTE) == set(C_SEGMENTS)


def test_span_labels_runs():
    assert span([]) == "—"
    assert span([210, 240, 270]) == "D210–D270"
    assert span([7, 30, 40, 360]) == "D7, D30–D40, D360"


def test_final_long_has_17_horizons_per_segment_and_blank_means_no_value(R):
    t = R.final_long()
    assert len(t) == 8 * 17
    assert (t.groupby("segment")["horizon"].apply(tuple) == HORIZONS).all()
    assert (t["status"].str.startswith("blank") == t["value"].isna()).all()
    assert t["reason"].str.len().gt(0).all()


def test_final_long_values_never_decrease(R):
    for _, g in R.final_long().groupby("segment"):
        v = g["value"].dropna()
        assert (v.diff().dropna() >= -1e-12).all()


def test_check_against_csv_passes_on_the_exported_file(R):
    assert R.check_against_csv()["matches CSV"]


def test_check_against_csv_catches_a_changed_value(R, tmp_path):
    saved = pd.read_csv(CSV_PATH)
    i = saved["value"].first_valid_index()
    saved.loc[i, "value"] += 0.01
    path = tmp_path / "changed.csv"
    saved.to_csv(path, index=False)
    with pytest.raises(AssertionError, match="value differs"):
        R.check_against_csv(path)


def test_ftd_table_is_matured_users_and_never_grows(R):
    t = R.ftd_table()
    for seg in C_SEGMENTS:
        assert tuple(t.loc[short(seg)]) == cohort_points(R.cohort, seg).ftd_count
    assert (t.diff(axis=1).iloc[:, 1:] <= 0).all().all()


def test_mask_effect_matured_mean_is_the_cohort_mean(R):
    t = R.mask_effect(at=(90,))
    for seg in C_SEGMENTS:
        mean = cohort_points(R.cohort, seg).mean[HORIZONS.index(90)]
        assert t.loc[short(seg), "D90 matured only"] == pytest.approx(round(mean, 2))
        assert t.loc[short(seg), "D90 matured"] <= t.loc[short(seg), "users"]


def test_reference_only_is_allowed_exactly_where_ember_borrows(R):
    t = R.reference_usability()
    assert t.loc["ember", "reference-only allowed (D2)"]
    assert not t.loc[["fjord", "grove", "harbor"], "reference-only allowed (D2)"].any()


def test_scores_table_reproduces_the_notebook_03_figures(R):
    t = R.scores_table()
    assert t.loc[("aurora", "C backtest"), ["Baseline", "chosen"]].tolist() == [0.44, 0.11]
    assert t.loc[("dune", "A/B mask"), ["Baseline", "chosen"]].tolist() == [0.46, 0.33]
    assert t.loc[("ember", "A/B mask"), ["Baseline", "chosen"]].tolist() == [0.18, 0.14]


def test_whale_table_starts_each_segment_with_all_users_matching_the_answer(R):
    w = R.whale_table()
    final = R.final_long().set_index(["segment", "horizon"])["value"]
    for seg in w.index.get_level_values("segment").unique():
        d360 = w.loc[(seg, "all users"), "D360 published"]
        assert d360 == pytest.approx(round(final[(seg, 360)], 2), nan_ok=True)


def test_summary_md_holds_the_generated_headline_table(R):
    summary = (CSV_PATH.parents[1] / "SUMMARY.md").read_text()
    assert R.summary_markdown() in summary


def test_confidence_follows_the_rule(R):
    t = R.summary_table()
    assert t["confidence"].to_dict() == {
        "aurora": "medium", "borealis": "low", "cobalt": "low", "dune": "medium",
        "ember": "low", "fjord": "none", "grove": "none", "harbor": "none"}


def test_a_value_without_a_c_anchor_is_low_confidence(R):
    t = R.summary_table()
    for seg in C_SEGMENTS:
        g = R.gate_frame(seg)
        if g["value"].notna().any() and g["anchor"].isna().all():
            assert t.loc[short(seg), "confidence"] == "low", seg


def test_uncertainty_covers_exactly_the_observed_c_cells_with_500_users(R):
    u = R.uncertainty_table()
    f = R.final_long()
    observed = f[(f["source"] == "observed") & (f["users"] >= 500)]
    assert set(zip(u["segment"], u["horizon"])) == set(zip(observed["segment"], observed["horizon"]))
    assert (u["ci_low"] <= u["mean"]).all() and (u["mean"] <= u["ci_high"]).all()
    assert (u["se"] > 0).all()
    other = f.drop(observed.index)
    assert other[["se", "ci_low", "ci_high"]].isna().all().all()


def test_uncertainty_is_the_raw_mean_and_its_standard_error(R):
    u = R.uncertainty_table().set_index(["segment", "horizon"])
    x = R.cohort.loc[R.cohort["segment"] == "segment_cobalt", "vtd_d150"].dropna()
    assert u.loc[("cobalt", 150), "users"] == len(x) == 643
    assert u.loc[("cobalt", 150), "mean"] == pytest.approx(-37.85, abs=0.005)
    assert u.loc[("cobalt", 150), "se"] == pytest.approx(x.std(ddof=1) / len(x) ** 0.5)
    assert u.loc[("cobalt", 150), "se"] == pytest.approx(47.23, abs=0.005)


def test_bootstrap_interval_is_reproducible(R):
    again = Report(R.cohort, R.reference, R.bands, R.fixtures).uncertainty_table()
    pd.testing.assert_frame_equal(again, R.uncertainty_table())


def test_market_gap_table_compares_observed_a_and_b_only(R):
    t = R.market_gap_table()
    assert set(t.index) == {"aurora", "dune", "ember"}
    assert t.loc["dune"].tolist() == ["D360", 33.67, 82.67, 2.46]
    assert t.loc["aurora"].tolist() == ["D210", 18.65, 111.71, 5.99]
