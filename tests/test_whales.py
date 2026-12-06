import pandas as pd

from ltv.data import load_cohort
from ltv.whales import largest_step, peak_abs, whale_groups, whale_variants
from stubs import cohort_of


def _cohort():
    """Segment s: one user of peak 3960, then 1000 users of peak 360 - 0.01 i (vtd_dN =
    base + N, so the peak is at D360). The largest step is 3960 / 360 = 11x.
    Segment t: an untouched bystander."""
    users = [("big", "s", 360, 3600.0)]
    users += [(f"u{i}", "s", 360, -i * 0.01) for i in range(1000)]
    users += [("t0", "t", 360, 5000.0)]
    return cohort_of(users)


def test_peak_abs_ignores_immature_cells_and_takes_abs():
    c = cohort_of([("a", "s", 7, -50.0), ("b", "s", 360, 0.0)])
    assert peak_abs(c).tolist() == [43.0, 360.0]  # a: |-50 + 7|, only D7 matured


def test_gap_group_is_users_above_the_largest_step():
    c = _cohort()
    g = whale_groups(c, "s")
    assert c.loc[g["gap"], "user_id"].tolist() == ["big"]
    assert largest_step(c, "s") == 11.0


def test_no_gap_group_when_no_step_reaches_the_ratio():
    c = _cohort()
    assert len(whale_groups(c, "s", gap_ratio=20.0)["gap"]) == 0


def test_tail_group_is_the_top_share_by_peak():
    c = _cohort()
    tail = whale_groups(c, "s")["tail"]  # int(1001 * 0.003) = 3
    assert c.loc[tail, "user_id"].tolist() == ["big", "u0", "u1"]


def test_variants_drop_only_the_segments_whales_and_skip_repeats():
    c = _cohort()
    v = whale_variants(c, "s", top=1)  # top 1 == gap group: skipped as a repeat
    assert list(v) == ["all users", "without gap (1)", "without tail (3)"]
    assert v["all users"] is c
    assert "t0" in v["without tail (3)"]["user_id"].tolist()
    assert len(v["without tail (3)"]) == len(c) - 3


def test_matches_notebook_03_on_the_real_data():
    """Notebook 03's recorded group sizes (decision table): aurora gap 2 / tail 18,
    borealis gap 1 / tail 15, cobalt gap 2 / tail 5, dune gap 1 / tail 2, ember tail 1."""
    c = load_cohort()
    sizes = {s: {k: len(v) for k, v in whale_groups(c, f"segment_{s}").items()}
             for s in ("aurora", "borealis", "dune", "ember")}
    assert sizes["aurora"] == {"gap": 2, "tail": 18}
    assert sizes["borealis"] == {"gap": 1, "tail": 15}
    assert sizes["dune"] == {"gap": 1, "tail": 2}
    assert sizes["ember"]["tail"] == 1
    assert {k: len(v) for k, v in whale_groups(c, "segment_cobalt").items()} == {"gap": 2, "tail": 5}
    assert isinstance(whale_groups(c, "segment_ember")["gap"], pd.Index)
