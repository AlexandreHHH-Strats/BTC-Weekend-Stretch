"""Redraw the three charts from the trade lists in results/ (the example trade also needs the downloaded data).

    python make_charts.py
"""
import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from weekend_stretch import ROOT, load

BG, FG, MUTED, GRID = "#0B0E14", "#F1F3F7", "#98A2B5", "#2A3344"
ORANGE, BLUE = "#C98500", "#3987E5"
LISTS = [("trades_adjusted_settings", "Settings re-chosen every 6 months", ORANGE),
         ("trades_fixed_rules", "Exact rules, never adjusted", BLUE)]
plt.rcParams.update({"figure.facecolor": BG, "axes.facecolor": BG, "savefig.facecolor": BG, "text.color": FG,
                     "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED, "axes.edgecolor": GRID,
                     "grid.color": GRID, "font.size": 12, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.axisbelow": True, "text.parse_math": False, "legend.frameon": False})


def dollars(v, _=None):
    return f"{'-' if v < 0 else ''}${abs(v):,.0f}"


def start(title, subtitle):
    fig, ax = plt.subplots(figsize=(12, 6.5), dpi=150)
    fig.subplots_adjust(left=0.08, right=0.93, top=0.80, bottom=0.09)
    fig.text(0.08, 0.93, title, size=20, weight="bold")
    fig.text(0.08, 0.88, subtitle, size=12, color=MUTED)
    ax.grid(axis="y", lw=0.8)
    ax.tick_params(length=0)
    return fig, ax


def equity(lists, out):
    fig, ax = start("Cumulative profit after costs", "BTC Weekend Stretch, $5,000 position per trade, January 2022 to November 2026")
    for (_, label, color), t in zip(LISTS, lists):
        x, y = t["exit_time"], t["pnl"].cumsum()
        ax.step(x, y, where="post", color=color, lw=2, label=label)
        ax.plot(x.iloc[-1], y.iloc[-1], "o", ms=9, color=color, mec=BG, mew=2)
        ax.annotate(dollars(y.iloc[-1]), (x.iloc[-1], y.iloc[-1]), xytext=(10, 0), textcoords="offset points",
                    va="center", weight="bold")
    ax.axhline(0, color=MUTED, lw=1)
    ax.yaxis.set_major_formatter(dollars)
    ax.legend(loc="upper left")
    fig.savefig(out / "1_cumulative_profit.png")


def by_year(lists, out):
    fig, ax = start("Profit by year, after costs", "2022 and 2025 lost money. 2026 ends in early November")
    years = sorted(lists[0]["entry_time"].dt.year.unique())
    for i, ((_, label, color), t) in enumerate(zip(LISTS, lists)):
        v = t.groupby(t["entry_time"].dt.year)["pnl"].sum().reindex(years)
        bars = ax.bar(np.arange(len(years)) + (i - 0.5) * 0.24, v, 0.22, color=color, label=label)
        ax.bar_label(bars, [dollars(x) for x in v], padding=4, size=10, color=FG)
    ax.axhline(0, color=MUTED, lw=1)
    ax.set_xticks(range(len(years)), years)
    ax.margins(y=0.12)
    ax.yaxis.set_major_formatter(dollars)
    ax.legend(loc="upper left")
    fig.savefig(out / "2_profit_by_year.png")


def example(t, data, out):
    t = t[t["friday"] == "2025-12-05"].iloc[0]
    bars, _, _ = load(data)
    local = bars["local"]
    keep = (local >= pd.Timestamp("2025-12-05 15:59")) & (local < pd.Timestamp("2025-12-07 17:00"))
    x, y = local[keep], bars["close"][keep]
    fig, ax = start("A real trade: December 5 to 7, 2025",
                    f"Short at ${t.entry:,.0f}, out at the target, {dollars(t.pnl)} after costs. A good one, picked on purpose")
    fig.subplots_adjust(right=0.80)
    ax.plot(x, y, color=ORANGE, lw=1.5)
    level = t.anchor + 0.5 * t.atr
    for v, name in ((t.stop, "Stop"), (level, "Trigger"), (t.target, "Target"), (t.anchor, "Friday anchor")):
        ax.axhline(v, color=MUTED, lw=1.5, ls=(0, (6, 4)), zorder=1)
    # the target and the anchor are almost the same price here, so their names share one label
    for v, text in ((t.stop, f"Stop ${t.stop:,.0f}"), (level, f"Trigger ${level:,.0f}"),
                    ((t.target + t.anchor) / 2, f"Target ${t.target:,.0f}\nFriday anchor ${t.anchor:,.0f}")):
        ax.annotate(text, (1, v), xycoords=("axes fraction", "data"), xytext=(8, 0), textcoords="offset points", va="center")
    for when, price, name, dy in ((t.entry_time, t.entry, "Entry", 16), (t.exit_time, t.exit, "Exit", -20)):
        ax.plot(when, price, "o", ms=11, color=FG, mec=BG, mew=2, zorder=5)
        ax.annotate(name, (when, price), xytext=(0, dy), textcoords="offset points", ha="center", weight="bold")
    ax.yaxis.set_major_formatter(dollars)
    ax.xaxis.set_major_locator(mdates.HourLocator(byhour=(0, 12)))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%a %H:%M"))
    ax.set_ylim(min(y.min(), t.target) - 600, t.stop + 400)
    fig.savefig(out / "3_example_trade.png")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", type=Path, default=ROOT / "data")
    ap.add_argument("--out", type=Path, default=ROOT / "charts")
    a = ap.parse_args()
    lists = [pd.read_csv(ROOT / "results" / f"{n}.csv", parse_dates=["entry_time", "exit_time"]) for n, _, _ in LISTS]
    a.out.mkdir(exist_ok=True)
    equity(lists, a.out)
    by_year(lists, a.out)
    if (a.data / "BTCUSDT_1m.npz").exists():
        example(lists[1], a.data, a.out)
    else:
        print("Example trade skipped: run download_data.py first.")


if __name__ == "__main__":
    main()
