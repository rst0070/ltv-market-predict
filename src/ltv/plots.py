"""Plots for market_c_vtd.ipynb (docs/specs/final_notebook.md). Needs the notebook
dependency group (matplotlib). Each function takes a ltv.report.Report and draws what
its tables hold; nothing is computed here that a table does not also show."""

import math

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from IPython.display import display
from matplotlib.lines import Line2D

from ltv.chosen import C_SEGMENTS, CHOSEN
from ltv.evidence import cohort_points
from ltv.horizons import HORIZONS
from ltv.report import MIN_FTD, RULE, Report, short

INK, MUTED = "#191919", "#9c9c9c"
MARKET = {"C": INK, "A": "#2a9d6f", "B": "#b5409b"}
CURVE, FLAGGED, BLANKED = "#257de0", "#d9730d", "#9c9c9c"
ZONE_FILL = {"flag": "#fdf1e4", "blank": "#f0f0f0"}


def style():
    plt.rcParams.update({
        "figure.dpi": 110, "axes.spines.top": False, "axes.spines.right": False,
        "axes.edgecolor": "#bbbbbb", "axes.grid": True, "grid.color": "#ececec", "lines.linewidth": 2,
        "axes.titlesize": 10, "axes.labelsize": 9, "xtick.labelsize": 8, "ytick.labelsize": 8,
        "legend.fontsize": 8, "legend.frameon": False,
    })
    pd.set_option("display.width", 220, "display.max_columns", 30, "display.max_colwidth", 120)


def _grid(n=8, ncols=4, w=3.4, h=2.5, **kw):
    fig, axes = plt.subplots(-(-n // ncols), ncols, figsize=(w * ncols, h * -(-n // ncols)), **kw)
    return fig, np.atleast_1d(axes).ravel()


def plot_final(R: Report):
    """§0: all eight recommended curves. Solid = published, ringed = flagged; blank cells are not drawn."""
    long = R.final_long()
    fig, axes = _grid(sharex=True)
    for ax, (seg, t) in zip(axes, long.groupby("segment", sort=False)):
        pub, fl = t[t["status"] == "published"], t[t["status"] == "flagged"]
        ax.plot(pub["horizon"], pub["value"], "o-", color=CURVE, markersize=3, linewidth=1.5)
        ax.plot(fl["horizon"], fl["value"], "o", markersize=6, markerfacecolor="white",
                markeredgecolor=FLAGGED, markeredgewidth=1.5)
        ax.set_title(f"{seg}  ·  {t['value'].notna().sum()}/17 valued", loc="left")
        if t["value"].isna().all():
            ax.text(0.5, 0.5, "all 17 blank", transform=ax.transAxes, ha="center", color=MUTED)
            ax.set_yticks([])
        ax.set_xlim(0, 370)
    for ax in axes[4:]:
        ax.set_xlabel("horizon (days)")
    fig.legend(handles=[Line2D([], [], color=CURVE, marker="o", markersize=3, label="published"),
                        Line2D([], [], color=FLAGGED, marker="o", markerfacecolor="white", ls="", label="flagged")],
               loc="upper right", ncols=2)
    fig.suptitle("Recommended Market C cumulative VTD", x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.95))


def plot_ftd(R: Report):
    """§1: users matured to each horizon (log colour); outlined cells have >= 500."""
    ftd = R.ftd_table()
    fig, ax = plt.subplots(figsize=(12, 3.4))
    ax.grid(False)
    ax.imshow(np.log10(ftd.clip(lower=1)), cmap="Blues", aspect="auto", vmin=0, vmax=4)
    for i in range(ftd.shape[0]):
        for j in range(ftd.shape[1]):
            k = int(ftd.iat[i, j])
            ax.text(j, i, f"{k:,}", ha="center", va="center", fontsize=7, color="white" if k >= 1000 else INK)
            if k >= MIN_FTD:
                ax.add_patch(plt.Rectangle((j - 0.5, i - 0.5), 1, 1, fill=False, ec=INK, lw=1.2))
    ax.set_xticks(range(len(HORIZONS)), [f"D{n}" for n in HORIZONS])
    ax.set_yticks(range(len(ftd)), ftd.index)
    ax.set_title(f"Market C users matured to each horizon (days_observed ≥ n) · outlined = ≥ {MIN_FTD}", loc="left")
    fig.tight_layout()


def plot_shapes(R: Report, anchor: int = 30):
    """§3: shape, each curve divided by its own value at `anchor`. C: filled >= 500 users,
    hollow fewer. A/B: observed with >= 500 FTDs only (extrapolated rows are not evidence)."""
    fig, axes = _grid(sharex=True)
    for ax, seg in zip(axes, C_SEGMENTS):
        for m in ("A", "B"):
            u = R.usable_reference(seg, m)
            base = u.loc[u["horizon_days"] == anchor, "vtd"]
            if len(base) and base.iat[0] > 0:
                ax.plot(u["horizon_days"], u["vtd"] / base.iat[0], color=MARKET[m], linewidth=1.5)
        p = cohort_points(R.cohort, seg)
        i0 = HORIZONS.index(anchor)
        base = p.mean[i0]
        note = ""
        if base is not None and base > 0:
            x = [n for n, c in zip(HORIZONS, p.ftd_count) if c > 0]
            y = [m / base for m, c in zip(p.mean, p.ftd_count) if c > 0]
            k = [c for c in p.ftd_count if c > 0]
            ax.plot(x, y, color=MARKET["C"], linewidth=1)
            for xi, yi, ki in zip(x, y, k):
                ax.plot(xi, yi, "o", markersize=3.5, color=MARKET["C"],
                        markerfacecolor=MARKET["C"] if ki >= MIN_FTD else "white")
        else:
            note = f"  (C D{anchor} ≤ 0: no shape)"
        ax.axhline(1, color=MUTED, lw=0.8)
        ax.set_xlim(0, 370)
        ax.set_ylim(-1, 8)
        ax.set_title(short(seg) + note, loc="left")
    for ax in axes[4:]:
        ax.set_xlabel("horizon (days)")
    axes[0].set_ylabel(f"VTD ÷ VTD at D{anchor}")
    fig.legend(handles=[Line2D([], [], color=MARKET[m], label=f"Market {m}") for m in "CAB"]
               + [Line2D([], [], marker="o", ls="", mfc="white", mec=INK, label="C < 500 users")],
               loc="upper right", ncols=4)
    fig.suptitle(f"Shape: each curve indexed to its own D{anchor}", x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.95))


def plot_bands(R: Report):
    """§4: Baseline's error on the A/B mask by distance from the anchor (shaded: flag and blank zones)."""
    t = R.bands.table
    x = np.arange(len(t))
    fig, ax = plt.subplots(figsize=(8, 3.4))
    for i, (lo, hi) in enumerate(zip(t["lower"], t["upper"])):
        zone = RULE.zone(hi if math.isfinite(hi) else lo + 1)
        if zone in ZONE_FILL:
            ax.axvspan(i - 0.5, i + 0.5, color=ZONE_FILL[zone], zorder=0)
    for col, color, fmt in (("median_ape", CURVE, "o-"), ("mean_ape", INK, "o-"), ("share_off50", FLAGGED, "s:")):
        ax.plot(x, t[col], fmt, color=color, markersize=4, label=col.replace("_", " "))
    for i, n in enumerate(t["cells"]):
        ax.annotate(f"{n} cells", (i, 0), xycoords=("data", "axes fraction"), xytext=(0, 3),
                    textcoords="offset points", ha="center", fontsize=7, color=MUTED)
    ax.set_xticks(x, [f"({lo:g}, {hi:g}]" for lo, hi in zip(t["lower"], t["upper"])])
    ax.set_xlabel("distance = horizon ÷ anchor")
    ax.set_ylabel("absolute error (share of truth)")
    ax.set_title("Error grows with distance from the anchor → publish ≤ 2×, flag 2–6×, blank > 6×", loc="left")
    ax.legend(loc="upper left", bbox_to_anchor=(1.02, 1))
    fig.tight_layout()


def plot_gated(R: Report, seg: str, min_users: int = 100):
    """§5: one segment. C raw mean (filled >= 500 users, hollow fewer; thinner than
    `min_users` and off scale = triangle at the edge), observed A/B, and the chosen curve
    after the gate: solid = published, ringed = flagged, x = blanked by the gate."""
    t = R.gate_frame(seg)
    p = cohort_points(R.cohort, seg)
    fig, ax = plt.subplots(figsize=(9, 3.6))
    a = t["anchor"].dropna()
    if not a.empty:
        a = a.iloc[0]
        ax.axvspan(RULE.flag_above * a, min(RULE.blank_above * a, 370), color=ZONE_FILL["flag"], zorder=0)
        if RULE.blank_above * a < 370:
            ax.axvspan(RULE.blank_above * a, 370, color=ZONE_FILL["blank"], zorder=0)
        ax.axvline(a, color=INK, linestyle=":", linewidth=1)
        ax.annotate(f"anchor D{int(a)}", (a, 1), xycoords=("data", "axes fraction"), fontsize=8,
                    xytext=(3, -10), textcoords="offset points")
    core = list(t["inner_value"].dropna().astype(float))
    for m in ("A", "B"):
        u = R.usable_reference(seg, m)
        if len(u):
            ax.plot(u["horizon_days"], u["vtd"], color=MARKET[m], linewidth=1, alpha=0.7)
            core += u["vtd"].tolist()
    hs = [(n, c, m) for n, c, m in zip(HORIZONS, p.ftd_count, p.mean) if c > 0]
    core += [m for _, c, m in hs if c >= min_users]
    core = core or [m for _, _, m in hs] or [0.0]
    lo, hi = min(core + [0.0]), max(core)
    pad = 0.12 * (hi - lo or 1.0)
    lo, hi = lo - pad, hi + pad
    if hs:
        ax.plot([n for n, _, _ in hs], [min(max(m, lo), hi) for _, _, m in hs], color=INK, linewidth=1)
        for n, c, m in hs:
            if lo <= m <= hi:
                ax.plot(n, m, "o", markersize=4, color=INK, markerfacecolor=INK if c >= MIN_FTD else "white")
            else:
                y = hi if m > hi else lo
                ax.plot(n, y, "^" if m > hi else "v", markersize=6, color=INK, markerfacecolor="white", clip_on=False)
                ax.annotate(f"{m:.1f} ({c} users)", (n, y), fontsize=7, xytext=(4, -10 if m > hi else 4),
                            textcoords="offset points")
    ax.set_ylim(lo, hi)
    pub, fl, bl = (t[t["status"] == s] for s in ("published", "flagged", "blank (gate)"))
    ax.plot(pub["horizon"], pub["value"].astype(float), "o-", color=CURVE, markersize=5, linewidth=1.8)
    ax.plot(fl["horizon"], fl["value"].astype(float), "o", markersize=8, markerfacecolor="white",
            markeredgecolor=FLAGGED, markeredgewidth=1.8)
    ax.plot(bl["horizon"], bl["inner_value"].astype(float), "x", markersize=7, color=BLANKED, markeredgewidth=1.8)
    handles = [
        Line2D([], [], color=INK, marker="o", markersize=4, linewidth=1, label="C mean (hollow < 500 users)"),
        Line2D([], [], color=MARKET["A"], linewidth=1, label="A observed ≥ 500"),
        Line2D([], [], color=MARKET["B"], linewidth=1, label="B observed ≥ 500"),
        Line2D([], [], color=CURVE, marker="o", markersize=5, label="recommended: published"),
        Line2D([], [], color=FLAGGED, marker="o", markerfacecolor="white", ls="", label="flagged"),
        Line2D([], [], color=BLANKED, marker="x", ls="", label="blank (gate), at its pre-gate value"),
    ]
    ax.legend(handles=handles, loc="upper left", bbox_to_anchor=(1.02, 1))
    ax.set_title(f"{short(seg)}: {CHOSEN[seg].name} strategy, after the publish gate", loc="left")
    ax.set_xlabel("horizon (days)")
    ax.set_ylabel("cumulative VTD")
    ax.set_xlim(0, 370)
    fig.tight_layout()
    plt.show()


def card(R: Report, seg: str):
    """§5: one segment card, the plot and the facts table."""
    plot_gated(R, seg)
    display(R.card_table(seg))
