"""BTC Weekend Stretch: backtest of the exact rules from the video.

    python weekend_stretch.py                        # fixed rules, 2022 to 2026: 105 trades, PF 1.15
    python weekend_stretch.py --schedule             # settings re-chosen every six months: 122 trades, PF 1.26
    python weekend_stretch.py --trigger 0.3 --stop 1 # try to break it with your own settings

Rules (all times Chicago):
  1. Anchor = close of the Friday 15:59 one-minute bar.
  2. ATR    = 14-day average true range (Wilder), including Friday. Days run 17:00 to 16:00, weekends left out.
  3. Entry  = the first one-minute close at least TRIGGER x ATR from the anchor, traded AGAINST the move at the next open.
  4. Target = TARGET x ATR from the entry. Stop = STOP x ATR from the entry.
  5. Neither hit: close at the end of the Sunday 16:59 bar. At most one trade per weekend.

Fills: the stop fills at its level, or at the bar's open if price gapped through it. The target needs price to trade
0.01% beyond it. If one bar touches both, the stop counts. Exits are checked from the bar after the entry bar.
Costs: 0.055% taker fee on entry and exit, 0.01% slippage on the entry and on stop / time exits, real funding payments.

Research and education only. Not financial advice.
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
TZ = "America/Chicago"
FEE = 0.00055        # taker fee per side
SLIP = 0.0001        # slippage per market fill
THROUGH = 0.0001     # how far price must trade beyond the target before it counts as filled
ATR_DAYS = 14


def load(folder):
    z = np.load(folder / "BTCUSDT_1m.npz")
    bars = {k: z[k] for k in ("open", "high", "low", "close")}
    bars["ms"] = z["time_ms"]
    bars["local"] = pd.to_datetime(z["time_ms"], unit="ms", utc=True).tz_convert(TZ).tz_localize(None)
    f = pd.read_csv(folder / "BTCUSDT_funding.csv")
    funding_ms = f["time_ms"].to_numpy(np.int64) // 60000 * 60000
    return bars, funding_ms, np.r_[0.0, np.cumsum(f["rate"].to_numpy(float))]


def daily_atr(bars, weekday, minute):
    """{session date: ATR known at that session's 16:00 close}."""
    weekend = ((weekday == 4) & (minute >= 960)) | (weekday == 5) | ((weekday == 6) & (minute < 1020))
    daily_break = (minute >= 960) & (minute < 1020)
    keep = ~(weekend | daily_break)
    day = (bars["local"][keep] + np.timedelta64(7, "h")).normalize()  # 17:00 starts the next day's session
    d = pd.DataFrame({k: bars[k][keep] for k in ("high", "low", "close")}).groupby(day).agg(
        {"high": "max", "low": "min", "close": "last"})
    prev = d["close"].shift()
    tr = pd.concat([d["high"] - d["low"], (d["high"] - prev).abs(), (d["low"] - prev).abs()], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1 / ATR_DAYS, adjust=False).mean()
    atr.iloc[:ATR_DAYS] = np.nan
    return atr.to_dict()


def weekends(bars):
    """Yield (friday, anchor, atr, first bar, last bar) for every tradable weekend."""
    local = bars["local"]
    weekday, minute = local.dayofweek.to_numpy(), (local.hour * 60 + local.minute).to_numpy()
    atr = daily_atr(bars, weekday, minute)
    inside = ((weekday == 4) & (minute >= 960)) | (weekday == 5) | ((weekday == 6) & (minute < 1020))
    outside = np.r_[np.flatnonzero(~inside), len(inside)]
    for r in np.flatnonzero((weekday == 4) & (minute == 959)):
        a = r + 1
        last = outside[np.searchsorted(outside, a)] - 1
        friday = local[r].normalize()
        if last - a >= 60 and atr.get(friday, np.nan) > 0:
            yield friday, bars["close"][r], atr[friday], a, last


def trade_weekend(bars, funding_ms, funding_sum, weekend, trigger, target, stop, direction, notional):
    friday, anchor, atr, a, last = weekend
    o, h, l, c = (bars[k] for k in ("open", "high", "low", "close"))
    move = (c[a:last + 1] - anchor) / atr
    hit = np.flatnonzero(np.abs(move) >= trigger)
    if not len(hit) or a + hit[0] + 1 > last:
        return None
    j = a + hit[0] + 1                               # entry bar
    side = int(direction * np.sign(move[hit[0]]))    # direction -1 = fade the move
    entry = o[j]
    stop_px, target_px = entry - side * stop * atr, entry + side * target * atr

    hh, ll = h[j + 1:last + 1], l[j + 1:last + 1]
    if side == 1:
        stops, targets = np.flatnonzero(ll <= stop_px), np.flatnonzero(hh >= target_px * (1 + THROUGH))
    else:
        stops, targets = np.flatnonzero(hh >= stop_px), np.flatnonzero(ll <= target_px * (1 - THROUGH))
    first_stop = stops[0] if len(stops) else np.inf
    first_target = targets[0] if len(targets) else np.inf
    if first_stop < np.inf and first_stop <= first_target:
        k, reason = j + 1 + int(first_stop), "stop"
        exit_px = min(stop_px, o[k]) if side == 1 else max(stop_px, o[k])
    elif first_target < np.inf:
        k, reason, exit_px = j + 1 + int(first_target), "target", target_px
    else:
        k, reason, exit_px = last, "time", c[last]

    i0, i1 = np.searchsorted(funding_ms, [bars["ms"][j], bars["ms"][k]], "right")
    funding = side * (funding_sum[i1] - funding_sum[i0]) * notional
    gross = side * (exit_px - entry) / entry * notional
    fees = FEE * notional * (1 + exit_px / entry)
    slippage = SLIP * notional * (1 if reason == "target" else 2)
    return dict(friday=friday.date(), side="long" if side == 1 else "short", anchor=anchor, atr=round(atr, 2),
                entry_time=bars["local"][j], entry=entry, stop=round(stop_px, 2), target=round(target_px, 2),
                exit_time=bars["local"][k], exit=round(exit_px, 2), exit_reason=reason, gross=round(gross, 2),
                fees=round(fees, 2), slippage=round(slippage, 2), funding=round(funding, 2),
                pnl=round(gross - funding - fees - slippage, 4))


def half_year(day):
    return f"{day.year}H{1 if day.month <= 6 else 2}"


def backtest(data, settings_for, start, end, notional):
    bars, funding_ms, funding_sum = data
    rows = []
    for w in weekends(bars):
        # A weekend can straddle two half-years. The entry time decides which period's settings apply.
        for period in dict.fromkeys((half_year(w[0]), half_year(w[0] + np.timedelta64(2, "D")))):
            settings = settings_for(period)
            t = settings and trade_weekend(bars, funding_ms, funding_sum, w, *settings, notional)
            if t and half_year(t["entry_time"]) == period and pd.Timestamp(start) <= t["entry_time"] < pd.Timestamp(end):
                rows.append(t)
                break
    return pd.DataFrame(rows)


def summary(t):
    p = t["pnl"]
    curve = np.r_[0.0, p.cumsum()]
    pf = p[p > 0].sum() / -p[p < 0].sum() if (p < 0).any() else np.inf
    print(f"{len(t)} trades | {100 * (p > 0).mean():.0f}% winners | profit factor {pf:.2f} | net ${p.sum():,.0f} | "
          f"max drawdown ${(np.maximum.accumulate(curve) - curve).max():,.0f}")
    print(t.groupby(pd.to_datetime(t["entry_time"]).dt.year)["pnl"].agg(trades="size", net="sum").round(0).to_string())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--trigger", type=float, default=0.5, help="entry distance from the anchor, in ATR")
    ap.add_argument("--target", type=float, default=0.5, help="target distance from the entry, in ATR")
    ap.add_argument("--stop", type=float, default=0.5, help="stop distance from the entry, in ATR")
    ap.add_argument("--follow", action="store_true", help="trade with the move instead of against it")
    ap.add_argument("--schedule", action="store_true", help="use results/settings_by_period.csv instead of fixed settings")
    ap.add_argument("--start", default="2022-01-01", help="first entry date to include")
    ap.add_argument("--end", default="2026-11-06", help="entries from this date on are left out")
    ap.add_argument("--notional", type=float, default=5000, help="position size in dollars")
    ap.add_argument("--data", type=Path, default=ROOT / "data")
    ap.add_argument("--out", type=Path, help="save the trades to this CSV")
    a = ap.parse_args()
    if not (a.data / "BTCUSDT_1m.npz").exists():
        raise SystemExit("No data yet. Run: python download_data.py")

    if a.schedule:
        s = pd.read_csv(ROOT / "results" / "settings_by_period.csv").set_index("period")

        def settings_for(period):
            if period not in s.index:
                return None  # no settings were chosen for this period, so no trades
            r = s.loc[period]
            return r["trigger"], r["target"], r["stop"], -1
    else:
        def settings_for(period):
            return a.trigger, a.target, a.stop, 1 if a.follow else -1

    trades = backtest(load(a.data), settings_for, a.start, a.end, a.notional)
    if trades.empty:
        raise SystemExit("No trades with these settings.")
    summary(trades)
    if a.out:
        trades.to_csv(a.out, index=False)
        print(f"Saved {a.out}")


if __name__ == "__main__":
    main()
