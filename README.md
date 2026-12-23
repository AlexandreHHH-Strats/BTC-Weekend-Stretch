# BTC Weekend Stretch

![24 tests, 1 survived](BTC-Weekend-Stretch/charts/thumbnail.png)

The strategy from my video **My Psychologist Made Me Share My Only Surviving Bitcoin Weekend Strategy**.

I ran 24 backtests on weekend crypto strategies. This is the only one I kept. It is a small, fragile edge, not a money machine. Here are the exact rules, the code and every trade, so you can try to break it.

**The idea:** on weekends many big players are away and the market is thinner, so a large move may be an overreaction. The strategy bets that price snaps back. It has no source article: it is a hypothesis I tested.

## The rules

All times are Chicago time. Market: BTCUSDT perpetual.

1. **Anchor:** the close of the Friday 3:59 PM one-minute candle.
2. **ATR:** the 14-day average true range, including Friday.
3. **Entry:** wait for the first one-minute close at least **0.5 ATR** away from the anchor. Trade **against** the move at the next candle's open.
4. **Target:** 0.5 ATR from the entry. **Stop:** 0.5 ATR from the entry.
5. **Time exit:** if neither is hit, close on Sunday just before 5 PM. One trade per weekend, at most.

The ATR uses days that run from 5 PM to 4 PM, with weekends left out, and Wilder smoothing. A chart that includes weekends will show a different ATR.

![A real trade](BTC-Weekend-Stretch/charts/3_example_trade.png)

## The results

January 2022 to November 2026, fixed $5,000 position, after fees, slippage and funding.

| | Exact rules, never adjusted | Settings re-chosen every 6 months |
|---|---|---|
| Trades | 105 | 122 |
| Winners | 55% | 61% |
| Profit factor | **1.15** | **1.26** |
| Net profit | $495 | $893 |
| Worst drawdown | $686 | $686 |

If you copy the rules above, the **left column** is yours. It is below my own minimum profit factor of 1.20.

The right column is the main result in the video. Every six months the settings were chosen on past data only, then traded on the next six months. In 7 of 10 periods that gave exactly the rules above. In the other 3 the distances changed. The settings used are in [`results/settings_by_period.csv`](BTC-Weekend-Stretch/results/settings_by_period.csv). The process that chose them is not part of this repo.

![Cumulative profit](BTC-Weekend-Stretch/charts/1_cumulative_profit.png)

![Profit by year](BTC-Weekend-Stretch/charts/2_profit_by_year.png)

$5,000 is the position size, not the risk. In the right column, the loss if the stop is hit averages $134 per trade, costs included, and is usually $85 to $185.

## Why I don't fully trust it

These numbers are for the right column, unless noted.

- **Luck is not ruled out.** Resampling the results gives a profit factor anywhere from 0.81 to 2.06 (90% range). Below 1 means losing money.
- **It leans on a few winners.** Without the best 5 trades, the result is -$169. With the exact rules, it is -$231.
- **Shorts made all the money.** Shorts +$1,110, longs -$217.
- **Only Bitcoin passed.** The same test gave a profit factor of 1.12 on SOL, 0.99 on ETH and 0.78 on XRP.
- **It is the survivor of 24 tests.** Try enough ideas and one will look good by chance.
- **The market changed.** CME crypto futures have traded around the clock since May 29, 2026, so the weekend closure behind the idea is gone. Only 9 trades since then.

## Run it yourself

You need Python 3.10 or newer. No exchange account or API key is needed.

```
cd BTC-Weekend-Stretch
pip install -r code/requirements.txt
python code/download_data.py
python code/weekend_stretch.py
python code/weekend_stretch.py --schedule
```

The fourth command gives the left column, the fifth gives the right one. The download is public Binance data and takes a few minutes at most on a normal connection.

Try to break it, from the same folder:

```
python code/weekend_stretch.py --trigger 0.3 --target 0.5 --stop 1
python code/weekend_stretch.py --follow
python code/weekend_stretch.py --start 2020-01-01
python code/weekend_stretch.py --out my_trades.csv
```

2020 and 2021 were used to choose settings, so don't count them as a fair test.

## How trades are filled

- **Fees:** 0.055% on entry and on exit (Bybit's taker rate). Prices and funding come from Binance.
- **Slippage:** 0.01% on the entry, and on stop and time exits.
- **Funding:** the real payments during the trade.
- **Stop:** fills at its level, or at the candle's open if price jumped past it.
- **Target:** counts only if price trades 0.01% beyond it.
- **Both in one candle:** counted as a stop.

## What's in the folder

| Path | What it is |
|---|---|
| [`code/weekend_stretch.py`](BTC-Weekend-Stretch/code/weekend_stretch.py) | The strategy and backtest |
| [`code/download_data.py`](BTC-Weekend-Stretch/code/download_data.py) | Downloads the price and funding data |
| [`code/make_charts.py`](BTC-Weekend-Stretch/code/make_charts.py) | Redraws the charts |
| [`results/trades_fixed_rules.csv`](BTC-Weekend-Stretch/results/trades_fixed_rules.csv) | All 105 trades with the exact rules |
| [`results/trades_adjusted_settings.csv`](BTC-Weekend-Stretch/results/trades_adjusted_settings.csv) | All 122 trades with the settings re-chosen |
| [`results/settings_by_period.csv`](BTC-Weekend-Stretch/results/settings_by_period.csv) | The settings used in each half-year |

## Further reading

Kunimoto & Kakamu (2021), [Is Bitcoin really a currency? A viewpoint of a stochastic volatility model](https://arxiv.org/abs/2111.15351). They found Bitcoin calmer on weekends. That is about volatility, not proof that this strategy works.

---

Research and education only. Not financial advice. Past results do not predict future results. If you break it, tell me. Gently.
