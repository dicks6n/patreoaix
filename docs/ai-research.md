# How the AI reads history

The Market Overview scanner now reads **66 indicator rules** on every market and weighs each one by what it
actually earned on **years of history**. This page explains the pieces and how to fill them on the server.

## The pieces

| File | What it does |
|---|---|
| `store/indicators.py` | Every indicator (moving averages, Supertrend, Ichimoku, MACD, RSI, Stochastic, CCI, ADX, Bollinger, Keltner, Donchian, squeeze, volume indicators, candle patterns, structure…) and one vote per candle for each rule. No look-ahead. |
| `store/history.py` | Years of candles on disk (`history/<SYMBOL>_<tf>.npz`): download from Deriv, import CSVs, build bigger timeframes, hourly updates. |
| `store/research.py` | The study: every rule tested on every candle (spread included), older 70 % vs newest 30 %, per year; single-candle patterns; NFP/CPI news candles. Writes `history/brain_<SYMBOL>_<tf>.json`. |
| `store/signal_engine.py` | Two new scanners: **All indicators** (weighted by the brain) and **History edge** (does this candle match a proven pattern). |
| Market Overview | "All indicators & what history taught the AI" panel under Scanner confluence. |

A rule only gets a vote if it **made money in the older years and in the newer years it never saw**, after the
spread. On a random market nothing passes (tested). Past results do not guarantee future ones.

## Fill it on PythonAnywhere (once)

In a Bash console, inside the project with `workon venv`:

```
# 1. History from Deriv (a few minutes per market and timeframe)
python manage.py history --backfill XAUUSD,EURUSD,GBPUSD,USDJPY --tf 15m,1h,4h,1d --years 10
python manage.py history --show

# 2. Let the AI study it (seconds per series)
python manage.py research XAUUSD,EURUSD,GBPUSD,USDJPY --tf 15m,1h,4h,1d
python manage.py research XAUUSD --tf 15m --show
```

Deriv keeps different depths per timeframe; `history --show` tells you how many years arrived.

After that, the always-on `run_background` task updates the history every hour and rebuilds the study once a week.

## 20–30 years and 1-minute scalping data

Free 1-minute history: **Dukascopy** (from ~2003, gold ~2009) or **HistData.com** (forex M1 from 2000).
Download the CSV on your computer, upload it to the server (Files tab), then:

```
python manage.py history --import XAUUSD_M1.csv --symbol XAUUSD --tf 1m --resample 5m,15m,1h,4h,1d
# HistData times are New York (EST, no DST): add --tz -5
python manage.py research XAUUSD --tf 5m,15m,1h
```

CSV files with tick volume switch the volume indicators on. Spot forex and gold have no central volume, so
tick volume (how often the price changed) is the best there is.

## News candles

The study uses the releases stored by `python manage.py news_history --backfill 5`. With 1-minute or 5-minute
history it measures the first candle after each NFP / CPI / PPI / FOMC release: its size versus normal, how often
price kept going its way after 3, 6 and 12 candles, and how it reacted to a beat or a miss of the forecast.
