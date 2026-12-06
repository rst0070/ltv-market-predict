"""Tables for market_c_vtd.ipynb, the reviewer-facing notebook (docs/specs/final_notebook.md).

Pandas only: plots are in ltv.plots, so tests run without matplotlib. Nothing here
estimates or gates a value; it calls ltv.chosen, ltv.gate, ltv.evaluate and ltv.whales
and lays out what they return. Most helpers were moved out of notebooks 01, 03 and 04.
"""

import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from ltv.chosen import C_SEGMENTS, CHOSEN, ROUTE
from ltv.data import DATA_DIR, load_cohort, load_reference, load_unmasked
from ltv.evaluate import by_segment, curve_scores, evaluate
from ltv.evidence import c_evidence
from ltv.fixtures import ab_mask_fixtures, backtest_fixture
from ltv.gate import Bands, Rule, calibrate, explain
from ltv.horizons import HORIZONS, vtd_col
from ltv.strategies.baseline import Baseline
from ltv.strategies.flat import Flat
from ltv.strategy import Strategy
from ltv.whales import whale_variants

MIN_FTD = 500
KS = (30, 60, 90, 120)                 # C backtest shifts (notebooks 02-04)
LAST_KNOWN = (30, 60, 90, 120, 180)    # A/B mask cutoffs (notebooks 02-04)
EDGES = (2.0, 3.0, 4.0, 6.0)           # band edges (publish_gate.md 3a)
RULE = Rule()                          # D9: anchor on >= 500 users, flag above 2x, blank above 6x
CSV_PATH = DATA_DIR.parent / "outputs" / "market_c_curves.csv"
STATUSES = ("published", "flagged", "blank (gate)", "blank (strategy)")
FINAL_COLUMNS = ["segment", "horizon", "strategy", "value", "source", "status", "users", "anchor", "distance",
                 "expected_error", "share_off50", "inner_value", "reason", "se", "ci_low", "ci_high"]
BOOT_N = 1000                          # bootstrap user resamples per observed C cell
BOOT_SEED = 20261207                   # fixed: the intervals are reproducible
TESTS = {"backtest": "C backtest", "ab_mask": "A/B mask"}


def short(seg: str) -> str:
    return seg.removeprefix("segment_")


def span(horizons) -> str:
    """'D210–D360' style label for a set of horizons (comma-separated runs), or '—'."""
    hs = [h for h in HORIZONS if h in set(horizons)]
    if not hs:
        return "—"
    runs, start, prev = [], hs[0], hs[0]
    for h in hs[1:]:
        if HORIZONS.index(h) != HORIZONS.index(prev) + 1:
            runs.append((start, prev))
            start = h
        prev = h
    runs.append((start, prev))
    return ", ".join(f"D{a}" if a == b else f"D{a}–D{b}" for a, b in runs)


def status(inner_source: str, zone: str, value) -> str:
    """One of STATUSES. A blank the strategy already made (D2, D3) is not the gate's."""
    if inner_source == "unavailable":
        return "blank (strategy)"
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "blank (gate)"
    return "flagged" if zone == "flag" else "published"


def bootstrap_ci(x: np.ndarray, rng: np.random.Generator, n_boot: int = BOOT_N) -> tuple[float, float]:
    """95% percentile interval of the mean of x, over n_boot resamples of its users."""
    means = np.array([x[rng.integers(0, len(x), len(x))].mean() for _ in range(n_boot)])
    lo, hi = np.percentile(means, [2.5, 97.5])
    return float(lo), float(hi)


def anchor_label(t: pd.DataFrame) -> str:
    a = t["anchor"].dropna()
    return "none" if a.empty else f"D{int(a.iloc[0])}"


@dataclass(eq=False)
class Report:
    """Everything the notebook shows, computed from the two parquet files."""

    cohort: pd.DataFrame
    reference: pd.DataFrame
    bands: Bands
    fixtures: list
    _curves: dict = field(default_factory=dict, repr=False)
    _whales: pd.DataFrame | None = field(default=None, repr=False)
    _uncertainty: pd.DataFrame | None = field(default=None, repr=False)

    @classmethod
    def load(cls) -> "Report":
        cohort, reference = load_cohort(), load_reference()
        fixtures = [backtest_fixture(cohort, reference, k) for k in KS] + ab_mask_fixtures(reference, LAST_KNOWN)
        bands = calibrate(reference, list(C_SEGMENTS), LAST_KNOWN, RULE, EDGES)
        return cls(cohort, reference, bands, fixtures)

    # --- §0 answer --------------------------------------------------------------

    def gate_frame(self, seg: str, cohort: pd.DataFrame | None = None) -> pd.DataFrame:
        """The gate's working for the chosen strategy on today's C (ltv.gate.explain),
        with the users behind each horizon and a status."""
        ev = c_evidence(self.cohort if cohort is None else cohort, self.reference, seg)
        t = explain(CHOSEN[seg].estimate(ev), ev, self.bands, RULE)
        t.insert(1, "users", ev.target.ftd_count)
        t["status"] = [status(s, z, v) for s, z, v in zip(t["inner_source"], t["zone"], t["value"])]
        return t

    def final_long(self) -> pd.DataFrame:
        """One row per segment and horizon: the recommended value and everything behind it
        (the same table notebook 04 writes to outputs/market_c_curves.csv)."""
        parts = []
        for seg in C_SEGMENTS:
            t = self.gate_frame(seg)
            t.insert(0, "segment", short(seg))
            t.insert(2, "strategy", CHOSEN[seg].name)
            parts.append(t)
        t = pd.concat(parts, ignore_index=True)
        for c in ("value", "inner_value"):
            t[c] = pd.to_numeric(t[c], errors="coerce")
        u = self.uncertainty_table()[["segment", "horizon", "se", "ci_low", "ci_high"]]
        t = t.merge(u, on=["segment", "horizon"], how="left", validate="one_to_one")
        return t[FINAL_COLUMNS]

    def final_wide(self) -> pd.DataFrame:
        """Segments x horizons: value to 2 decimals, '*' = flagged, '—' = blank."""
        long = self.final_long()

        def cell(r):
            if pd.isna(r["value"]):
                return "—"
            return f"{np.round(r['value'], 2):.2f}" + ("*" if r["status"] == "flagged" else "")  # as notebook 04

        t = long.assign(cell=long.apply(cell, axis=1)).pivot(index="segment", columns="horizon", values="cell")
        t = t.loc[[short(s) for s in C_SEGMENTS]]
        t.columns = [f"D{h}" for h in t.columns]
        t.insert(0, "route", [ROUTE[s] for s in C_SEGMENTS])
        return t

    def check_against_csv(self, path: Path = CSV_PATH) -> pd.Series:
        """Recompute the final table and assert it equals the CSV notebook 04 wrote:
        segment, horizon, strategy, source and status exactly, value to 1e-9. Returns counts."""
        now = self.final_long()
        saved = pd.read_csv(path)
        assert len(saved) == len(now), f"{path.name}: {len(saved)} rows, recomputed {len(now)}"
        for c in ("segment", "horizon", "strategy", "source", "status"):
            diff = (saved[c].astype(str) != now[c].astype(str))
            assert not diff.any(), f"{path.name}: column {c} differs at row {int(np.argmax(diff))}"
        for c in ("value", "se", "ci_low", "ci_high"):
            assert c in saved.columns, f"{path.name}: no column {c}"
            same = np.isclose(saved[c], now[c], rtol=0, atol=1e-9, equal_nan=True)
            assert same.all(), f"{path.name}: {c} differs at row {int(np.argmin(same))}"
        counts = now["status"].value_counts().reindex(STATUSES, fill_value=0)
        return pd.Series({"cells": len(now), "with a value": int(now["value"].notna().sum()),
                          **counts.to_dict(), "matches CSV": True}, name=path.name)

    # --- §1 maturity and §2 support ---------------------------------------------

    def uncertainty_table(self) -> pd.DataFrame:
        """Sampling error of every observed C cell (>= 500 matured users) the answer uses.

        mean is the raw mean of the matured users (the published value may be lifted by the
        running max above it); se = sd / sqrt(users); ci_low/ci_high = 95% percentile bootstrap
        interval of the mean over BOOT_N user resamples. The seed is fixed per cell
        (BOOT_SEED, segment, horizon), so the numbers do not depend on call order.
        """
        if self._uncertainty is None:
            rows = []
            for i, seg in enumerate(C_SEGMENTS):
                t = self.gate_frame(seg)
                users = self.cohort["segment"] == seg
                for _, r in t[(t["inner_source"] == "observed") & (t["users"] >= MIN_FTD)].iterrows():
                    n = int(r["horizon"])
                    x = self.cohort.loc[users, vtd_col(n)].dropna().to_numpy(dtype=float)
                    lo, hi = bootstrap_ci(x, np.random.default_rng((BOOT_SEED, i, n)))
                    rows.append({"segment": short(seg), "horizon": n, "users": len(x),
                                 "value": pd.to_numeric(r["value"], errors="coerce"), "mean": x.mean(),
                                 "se": x.std(ddof=1) / math.sqrt(len(x)), "ci_low": lo, "ci_high": hi})
            self._uncertainty = pd.DataFrame(rows)
        return self._uncertainty

    def uncertainty_view(self) -> pd.DataFrame:
        """uncertainty_table for the notebook: one row per observed C cell, to 2 decimals."""
        t = self.uncertainty_table().rename(columns={"value": "published"})
        return t.set_index(["segment", "horizon"]).round(2)

    def ftd_table(self) -> pd.DataFrame:
        """Segments x horizons: users matured to each horizon (days_observed >= n)."""
        t = pd.DataFrame({n: self.cohort.groupby("segment")[vtd_col(n)].count() for n in HORIZONS})
        t = t.loc[list(C_SEGMENTS)]
        t.index = t.index.map(short)
        return t

    def mask_effect(self, at=(90, 180, 360)) -> pd.DataFrame:
        """Mean VTD over every user (the source's immature cells included) against the mean
        over matured users only, at a few horizons. The gap is what the mask removes."""
        raw = load_unmasked()
        rows = {}
        for seg in C_SEGMENTS:
            users = self.cohort["segment"] == seg
            r = raw[raw["segment"] == seg]
            row = {"users": int(users.sum())}
            for n in at:
                matured = self.cohort.loc[users, vtd_col(n)].dropna()
                row[f"D{n} matured"] = len(matured)
                row[f"D{n} all users"] = r[vtd_col(n)].mean()
                row[f"D{n} matured only"] = matured.mean() if len(matured) else np.nan
            rows[short(seg)] = row
        return pd.DataFrame(rows).T.astype(float).round(2).astype({"users": int, **{f"D{n} matured": int for n in at}})

    def support_table(self) -> pd.DataFrame:
        """Per segment: users, how long they have been observed, and the horizons with
        >= 500 matured users (the production support rule)."""
        ftd = self.ftd_table()
        rows = {}
        for seg in C_SEGMENTS:
            s, days = short(seg), self.cohort.loc[self.cohort["segment"] == seg, "days_observed"]
            ok = [n for n in HORIZONS if ftd.loc[s, n] >= MIN_FTD]
            rows[s] = {"users": len(days), "median days observed": int(days.median()),
                       "max days observed": int(days.max()),
                       "horizons ≥ 500": len(ok), "last horizon ≥ 500": f"D{max(ok)}" if ok else "none",
                       "Baseline can fit (≥ 4)": len(ok) >= 4, "route": ROUTE[seg]}
        return pd.DataFrame(rows).T

    # --- §3 reference evidence --------------------------------------------------

    def usable_reference(self, seg: str, market: str) -> pd.DataFrame:
        """The market's points that count as evidence: observed with >= 500 FTDs."""
        r = self.reference
        r = r[(r["market"] == market) & (r["segment"] == seg)]
        r = r[(r["value_type"] == "observed") & (r["ftd_count"] >= MIN_FTD) & r["vtd"].notna()]
        return r.sort_values("horizon_days")

    def reference_usability(self) -> pd.DataFrame:
        """Per segment and market: whether the segment exists there, and how far it is
        observed with >= 500 FTDs (extrapolated rows are production's line, never evidence)."""
        rows = {}
        for seg in C_SEGMENTS:
            row = {}
            for m in ("A", "B"):
                present = ((self.reference["market"] == m) & (self.reference["segment"] == seg)).any()
                u = self.usable_reference(seg, m)
                row[f"{m}: usable to"] = (f"D{int(u['horizon_days'].max())}" if len(u) else "none") if present else "absent"
                row[f"{m}: D360"] = float(u.loc[u["horizon_days"] == 360, "vtd"].iloc[0]) if (u["horizon_days"] == 360).any() else np.nan
            row["markets usable"] = sum(len(self.usable_reference(seg, m)) > 0 for m in ("A", "B"))
            row["reference-only allowed (D2)"] = row["markets usable"] >= 2
            rows[short(seg)] = row
        return pd.DataFrame(rows).T

    # --- §4 method --------------------------------------------------------------

    def curves(self, strategy: Strategy) -> pd.DataFrame:
        """curve_scores of `strategy` on every fixture (cached by name)."""
        if strategy.name not in self._curves:
            self._curves[strategy.name] = curve_scores(evaluate(strategy, self.fixtures))
        return self._curves[strategy.name]

    def scores_table(self) -> pd.DataFrame:
        """The main figure: median WAPE per segment and test for Baseline, Flat and the
        chosen strategy (lower is better; NaN = no scored curve, e.g. Baseline blank)."""
        rows = []
        for seg in C_SEGMENTS:
            for kind, label in TESTS.items():
                row = {"segment": short(seg), "test": label}
                truth_n = np.nan
                for col, strategy in (("Baseline", Baseline()), ("Flat", Flat()), ("chosen", CHOSEN[seg])):
                    t = by_segment(self.curves(strategy))
                    key = (seg, kind, strategy.name)
                    row[col] = t.loc[key, "median_wape"] if key in t.index else np.nan
                    if key in t.index:
                        truth_n = t.loc[key, "min_truth_n"]
                row["chosen strategy"] = CHOSEN[seg].name
                row["thinnest truth (users)"] = truth_n
                rows.append(row)
        t = pd.DataFrame(rows).set_index(["segment", "test"])
        t[["Baseline", "Flat", "chosen"]] = t[["Baseline", "Flat", "chosen"]].astype(float).round(2)
        return t

    def bands_table(self) -> pd.DataFrame:
        """Baseline's error on the A/B mask by distance from the anchor: the bands every
        flagged cell quotes, and the reason for the 2x / 6x cutoffs (D9)."""
        t = self.bands.table.copy()
        t.index = [f"({lo:g}, {hi:g}]" for lo, hi in zip(t["lower"], t["upper"])]
        t.index.name = "distance"
        t.insert(0, "zone", [RULE.zone(hi if math.isfinite(hi) else lo + 1) for lo, hi in zip(t["lower"], t["upper"])])
        return t.drop(columns=["lower", "upper"]).round(2)

    # --- §5 segment cards -------------------------------------------------------

    def card_table(self, seg: str) -> pd.DataFrame:
        """One segment's facts: route, gate result, test scores, D360 with and without whales."""
        t = self.gate_frame(seg)
        s = self.scores_table().loc[short(seg)]
        flagged = t[t["status"] == "flagged"]
        err = flagged["expected_error"]
        whales = self.whale_table().loc[short(seg)] if short(seg) in self.whale_table().index.get_level_values(0) else None

        def score(label):
            r = s.loc[label]
            fmt = lambda v: "—" if pd.isna(v) else f"{v:.2f}"
            return f"{fmt(r['Baseline'])} → {fmt(r['chosen'])}  (Flat {fmt(r['Flat'])})"

        facts = {
            "route": ROUTE[seg],
            "strategy": CHOSEN[seg].name,
            "anchor": anchor_label(t),
            "published": span(t.loc[t["status"] == "published", "horizon"]),
            "flagged": span(flagged["horizon"]) + (
                "" if not len(err) else f"  (expected error {err.min():.2f})" if err.min() == err.max()
                else f"  (expected error {err.min():.2f}–{err.max():.2f})"),
            "blank": span(t.loc[t["status"].str.startswith("blank"), "horizon"]),
            "C backtest WAPE: Baseline → chosen": score("C backtest"),
            "A/B mask WAPE: Baseline → chosen": score("A/B mask"),
            "D360": "—" if pd.isna(t["value"].iloc[-1]) else f"{np.round(float(t['value'].iloc[-1]), 2):.2f}",
        }
        if whales is not None:
            for variant, r in whales.iterrows():
                if variant != "all users":
                    facts[f"D360 {variant}"] = "—" if pd.isna(r["D360 published"]) else f"{r['D360 published']:.2f}"
        return pd.DataFrame({short(seg): facts})

    def blank_table(self, segments=("segment_fjord", "segment_grove", "segment_harbor")) -> pd.DataFrame:
        """Segments left blank by the strategy: no C horizon reaches 500 users, and fewer
        than two markets have usable reference values (D2); no other segment is borrowed (D3)."""
        sup, ref = self.support_table(), self.reference_usability()
        rows = {}
        for seg in segments:
            s = short(seg)
            n = int(ref.loc[s, "markets usable"])
            rows[s] = {"users": sup.loc[s, "users"], "last horizon ≥ 500": sup.loc[s, "last horizon ≥ 500"],
                       "A: usable to": ref.loc[s, "A: usable to"], "B: usable to": ref.loc[s, "B: usable to"],
                       "why blank": (f"no C horizon ≥ 500 users, so no C trend; {n} usable market"
                                     f"{'' if n == 1 else 's'} < 2 (D2); no other segment's curve (D3)")}
        return pd.DataFrame(rows).T

    def market_gap_table(self) -> pd.DataFrame:
        """For each segment both markets observe (>= 500 FTDs): A and B at the last horizon
        both observe, and B ÷ A. How far one market can be from another for the same segment,
        which is why a single market is not enough for fjord and harbor (D2)."""
        rows = {}
        for seg in C_SEGMENTS:
            a = self.usable_reference(seg, "A").set_index("horizon_days")["vtd"]
            b = self.usable_reference(seg, "B").set_index("horizon_days")["vtd"]
            both = a.index.intersection(b.index)
            if len(both):
                h = int(both.max())
                rows[short(seg)] = {"last horizon both observe": f"D{h}", "A": float(a[h]), "B": float(b[h]),
                                    "B ÷ A": float(b[h] / a[h])}
        return pd.DataFrame(rows).T.astype({"A": float, "B": float, "B ÷ A": float}).round(2)

    # --- §6 extreme values ------------------------------------------------------

    def whale_table(self) -> pd.DataFrame:
        """D5: whales are kept. Per segment with a published value, the gated curve with
        all users and without each whale group (ltv.whales): anchor, D180, D360, flags, blanks."""
        if self._whales is None:
            rows = {}
            for seg in C_SEGMENTS:
                if self.gate_frame(seg)["value"].isna().all():
                    continue
                for name, frame in whale_variants(self.cohort, seg).items():
                    t = self.gate_frame(seg, frame)
                    v = pd.to_numeric(t["value"], errors="coerce")
                    rows[(short(seg), name)] = {
                        "anchor": anchor_label(t), "D180 published": v.iloc[HORIZONS.index(180)],
                        "D360 published": v.iloc[-1],
                        "flagged": span(t.loc[t["status"] == "flagged", "horizon"]),
                        "blank (gate)": span(t.loc[t["status"] == "blank (gate)", "horizon"]),
                    }
            t = pd.DataFrame(rows).T
            t.index.names = ["segment", "variant"]
            t[["D180 published", "D360 published"]] = t[["D180 published", "D360 published"]].astype(float).round(2)
            self._whales = t
        return self._whales

    # --- SUMMARY.md -------------------------------------------------------------

    def summary_table(self) -> pd.DataFrame:
        """The headline table of SUMMARY.md: key horizons, D360's range, and a confidence.

        D360 range: for a curve made from C history, the published D360 with all users and
        without each whale group (D5); for a reference-only curve, the two markets' D360.
        Confidence (a rule, not a judgement):
          none   every horizon blank;
          low    a value but no C anchor (no C horizon with >= 500 users), or some cell
                 flagged or blanked by the gate and the C backtest truth rests on fewer
                 than 100 users;
          medium otherwise. Nothing is "high": no segment has C support to D360.
        """
        wide, scores, whales, ref = self.final_wide(), self.scores_table(), self.whale_table(), self.reference_usability()
        rows = {}
        for seg in C_SEGMENTS:
            s, t = short(seg), self.gate_frame(seg)
            if t["value"].isna().all():
                confidence, rng = "none", "—"
            else:
                gated = t["status"].isin(["flagged", "blank (gate)"]).any()
                thin = scores.loc[(s, "C backtest"), "thinnest truth (users)"] < 100
                no_anchor = t["anchor"].isna().all()
                confidence = "low" if no_anchor or (gated and thin) else "medium"
                if ROUTE[seg].startswith("reference"):
                    lo, hi, why = ref.loc[s, "A: D360"], ref.loc[s, "B: D360"], "A vs B"
                    lo, hi = min(lo, hi), max(lo, hi)
                else:
                    v = whales.loc[s, "D360 published"]
                    why = "with / without whales" if pd.notna(v.loc["all users"]) else "without whales only"
                    lo, hi = v.dropna().min(), v.dropna().max()
                rng = f"{lo:.2f}–{hi:.2f} ({why})"
            rows[s] = {"route": ROUTE[seg], "D90": wide.loc[s, "D90"], "D180": wide.loc[s, "D180"],
                       "D360": wide.loc[s, "D360"], "D360 range": rng, "confidence": confidence}
        return pd.DataFrame(rows).T

    def summary_markdown(self) -> str:
        """summary_table as the markdown table SUMMARY.md must contain verbatim (tests/test_report.py)."""
        t = self.summary_table()
        cols = ["segment", *t.columns]
        lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
        lines += ["| " + " | ".join([s, *map(str, r)]) + " |" for s, r in t.iterrows()]
        return "\n".join(lines)
