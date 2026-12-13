"""
Fast gold scalper: 1-minute or 5-minute candles, entries on price-action triggers.

Triggers (read on the last CLOSED candle only, never on a candle still forming):
  sweep      Liquidity grab. The candle's wick runs past the high / low of the last
             LOOKBACK candles (where stops sit), then the candle closes back inside.
             Trade the reversal; stop beyond the wick.
  engulfing  The candle's body swallows the previous candle's body the other way,
             and is a real candle (at least ENGULF_MIN_ATR × ATR). Stop beyond it.
  rejection  Pin bar at a 10-candle extreme: long wick (≥ 2 × body, ≥ 60 % of the
             range) pointing into the extreme, closing away from it.

Risk on every trade: stop beyond the trigger candle + STOP_PAD_ATR × ATR, the stop
must be between MIN_STOP_ATR and MAX_STOP_ATR × ATR and at least MIN_STOP_SPREADS ×
the spread away (else the spread eats the trade), take profit RR × the risk, time
exit after HOLD candles.

backtest() replays years of history with the same code and the spread as a cost,
so the page can say what these entries actually did, not what they promise.
"""
import logging
import math
from datetime import datetime, timezone as dt_tz

import numpy as np

logger = logging.getLogger(__name__)

TIMEFRAMES = ('1m', '5m')
TRIGGERS = ('sweep', 'engulfing', 'rejection')
LABEL = {'sweep': 'Liquidity sweep', 'engulfing': 'Engulfing candle', 'rejection': 'Rejection wick'}
LOOKBACK = 20            # candles whose high / low count as resting liquidity
ATR_N = 14
EMA_N = 50
ENGULF_MIN_ATR = 0.3
STOP_PAD_ATR = 0.2
MIN_STOP_ATR, MAX_STOP_ATR = 0.5, 3.0
MIN_STOP_SPREADS = 4
RR = 1.5
HOLD = {'1m': 45, '5m': 30}     # candles before a time exit (45 min / 2.5 h)
SPREAD = 0.20                   # typical gold spread in dollars, used by the backtest


# ── indicators ─────────────────────────────────────────────────────────
def _atr(h, l, c, n=ATR_N):
    pc = np.concatenate(([c[0]], c[:-1]))
    tr = np.maximum(h - l, np.maximum(np.abs(h - pc), np.abs(l - pc)))
    out = np.full(len(c), np.nan)
    if len(c) > n:
        cs = np.cumsum(tr)
        out[n:] = (cs[n:] - cs[:-n]) / n
    return out


def _ema(c, n=EMA_N):
    a = 2 / (n + 1)
    out = np.empty(len(c))
    acc = c[0] if len(c) else 0.0
    for i, x in enumerate(c):            # plain loop: fine for live (600 bars) and the backtest (a few seconds)
        acc = acc + a * (x - acc)
        out[i] = acc
    return out


def _roll_min(x, n):
    from numpy.lib.stride_tricks import sliding_window_view
    out = np.full(len(x), np.nan)
    if len(x) > n:
        out[n:] = sliding_window_view(x, n)[:-1].min(axis=1)   # min of the n bars BEFORE i
    return out


def _roll_max(x, n):
    from numpy.lib.stride_tricks import sliding_window_view
    out = np.full(len(x), np.nan)
    if len(x) > n:
        out[n:] = sliding_window_view(x, n)[:-1].max(axis=1)
    return out


# ── triggers on every candle ───────────────────────────────────────────
def triggers(o, h, l, c):
    """Per candle: side (+1 buy, -1 sell, 0), trigger index (into TRIGGERS, -1), stop price, atr, ema."""
    n = len(c)
    atr, ema = _atr(h, l, c), _ema(c)
    lo20, hi20 = _roll_min(l, LOOKBACK), _roll_max(h, LOOKBACK)
    lo10, hi10 = _roll_min(l, 10), _roll_max(h, 10)
    body = np.abs(c - o)
    rng = np.maximum(h - l, 1e-9)
    po, pc = np.concatenate(([np.nan], o[:-1])), np.concatenate(([np.nan], c[:-1]))
    pbody = np.abs(pc - po)
    upw, dnw = h - np.maximum(o, c), np.minimum(o, c) - l

    with np.errstate(invalid='ignore'):
        sw_b = (l < lo20) & (c > lo20) & (c > o)
        sw_s = (h > hi20) & (c < hi20) & (c < o)
        en_b = (pc < po) & (c > o) & (c >= po) & (o <= pc) & (body >= pbody) & (body >= ENGULF_MIN_ATR * atr)
        en_s = (pc > po) & (c < o) & (c <= po) & (o >= pc) & (body >= pbody) & (body >= ENGULF_MIN_ATR * atr)
        rj_b = (dnw >= 2 * body) & (dnw >= 0.6 * rng) & (l <= lo10) & (rng >= 0.5 * atr)
        rj_s = (upw >= 2 * body) & (upw >= 0.6 * rng) & (h >= hi10) & (rng >= 0.5 * atr)

    side = np.zeros(n, dtype=np.int8)
    trig = np.full(n, -1, dtype=np.int8)
    # strongest first: a sweep that also engulfs counts as a sweep
    for k, (b, s) in reversed(list(enumerate([(sw_b, sw_s), (en_b, en_s), (rj_b, rj_s)]))):
        side[b] = 1; trig[b] = k
        side[s] = -1; trig[s] = k
    both = (sw_b | en_b | rj_b) & (sw_s | en_s | rj_s)     # conflicting candle: skip
    side[both] = 0; trig[both] = -1
    pad = STOP_PAD_ATR * np.nan_to_num(atr)
    stop = np.where(side > 0, l - pad, np.where(side < 0, h + pad, np.nan))
    side[np.isnan(atr)] = 0
    return side, trig, stop, atr, ema


def plan_for(side, close, stop, atr, spread):
    """Entry / stop / target for a trigger, or (None, reason)."""
    entry = close + spread if side > 0 else close
    risk = (entry - stop) * side
    if not (risk > 0) or not math.isfinite(risk):
        return None, 'no room for a stop'
    if risk < MIN_STOP_ATR * atr:
        stop = entry - side * MIN_STOP_ATR * atr
        risk = MIN_STOP_ATR * atr
    if risk > MAX_STOP_ATR * atr:
        return None, 'stop too far for a scalp'
    if spread > 0 and risk < MIN_STOP_SPREADS * spread:
        return None, 'stop too tight for the spread'
    return {'entry': entry, 'sl': stop, 'tp': entry + side * RR * risk, 'risk': risk}, ''


# ── live ───────────────────────────────────────────────────────────────
def read(candles, spread, trend_filter=True):
    """The last closed candle of `candles` (list of dicts, oldest first, the last one may still be forming).
    Returns {'side': 'BUY'/'SELL'/None, 'trigger', 'label', 'plan', 'time', 'why'}."""
    rows = [x for x in candles if x.get('time')]
    if len(rows) < LOOKBACK + ATR_N + 5:
        return {'side': None, 'why': 'not enough candles yet'}
    rows = rows[:-1]                     # the forming candle never triggers
    o = np.array([float(x['open']) for x in rows]); h = np.array([float(x['high']) for x in rows])
    l = np.array([float(x['low']) for x in rows]); c = np.array([float(x['close']) for x in rows])
    side, trig, stop, atr, ema = triggers(o, h, l, c)
    i = len(c) - 1
    t = rows[i]['time']
    if side[i] == 0:
        return {'side': None, 'time': t, 'why': 'no sweep, engulfing or rejection on the last candle'}
    name = TRIGGERS[trig[i]]
    s = 'BUY' if side[i] > 0 else 'SELL'
    if trend_filter and (c[i] - ema[i]) * side[i] < 0:
        return {'side': None, 'time': t, 'trigger': name, 'why': f'{LABEL[name].lower()} {s.lower()} against the {EMA_N}-candle trend'}
    plan, why = plan_for(int(side[i]), c[i], stop[i], atr[i], spread)
    if plan is None:
        return {'side': None, 'time': t, 'trigger': name, 'why': f'{LABEL[name].lower()} {s.lower()}: {why}'}
    return {'side': s, 'trigger': name, 'label': LABEL[name], 'plan': plan, 'time': t, 'why': ''}


# ── backtest on the history store ──────────────────────────────────────
def _session(ts):
    hr = ((ts // 3600) % 24).astype(int)
    return np.where(hr < 7, 'Asia', np.where(hr < 12, 'London', np.where(hr < 17, 'New York', 'Late')))


def backtest(data, tf, spread=SPREAD, trend_filter=True, start=None):
    """Replay every trigger in `data` ({'t','o','h','l','c'} arrays). Exits: stop first if a candle touches both.
    Returns per-trade arrays: t, side, trig, r (after the spread), session, year."""
    o, h, l, c = (data[k].astype(float) for k in 'ohlc')
    t = data['t']
    side, trig, stop, atr, ema = triggers(o, h, l, c)
    hold = HOLD[tf]
    idx = np.nonzero(side)[0]
    if start is not None:
        idx = idx[t[idx] >= start]
    out_t, out_s, out_k, out_r = [], [], [], []
    busy_until = -1
    for i in idx:
        if i <= busy_until or i + 1 >= len(c):        # one trade at a time, like a single-position scalper
            continue
        sd = int(side[i])
        if trend_filter and (c[i] - ema[i]) * sd < 0:
            continue
        plan, _ = plan_for(sd, c[i], stop[i], atr[i], spread)
        if plan is None:
            continue
        e, sl, tp, risk = plan['entry'], plan['sl'], plan['tp'], plan['risk']
        j_end = min(len(c) - 1, i + hold)
        r, j_exit = None, j_end
        for j in range(i + 1, j_end + 1):
            # bid candles: a buy exits on the bid; a sell exits on the ask (bid + spread)
            lo, hi = (l[j], h[j]) if sd > 0 else (l[j] + spread, h[j] + spread)
            hit_sl = lo <= sl if sd > 0 else hi >= sl
            hit_tp = hi >= tp if sd > 0 else lo <= tp
            if hit_sl:
                r, j_exit = -1.0, j
                break
            if hit_tp:
                r, j_exit = RR, j
                break
        if r is None:
            px = c[j_end] if sd > 0 else c[j_end] + spread
            r = (px - e) * sd / risk
        out_t.append(t[i]); out_s.append(sd); out_k.append(trig[i]); out_r.append(r)
        busy_until = j_exit
    tt = np.array(out_t, dtype=np.int64)
    return {'t': tt, 'side': np.array(out_s, dtype=np.int8), 'trig': np.array(out_k, dtype=np.int8),
            'r': np.array(out_r, dtype=float), 'session': _session(tt) if len(tt) else np.array([]),
            'year': np.array([datetime.fromtimestamp(int(x), dt_tz.utc).year for x in tt], dtype=int)}


def summary(bt):
    r = bt['r']
    n = len(r)
    if not n:
        return {'trades': 0}
    def s(mask):
        x = r[mask]
        return {'trades': int(len(x)), 'avg_r': round(float(x.mean()), 3) if len(x) else 0.0,
                'win_rate': round(float((x > 0).mean() * 100), 1) if len(x) else 0.0}
    out = s(np.ones(n, bool))
    out['by_trigger'] = {TRIGGERS[k]: s(bt['trig'] == k) for k in range(len(TRIGGERS))}
    out['by_session'] = {x: s(bt['session'] == x) for x in ('Asia', 'London', 'New York', 'Late')}
    out['by_year'] = {int(y): s(bt['year'] == y) for y in sorted(set(bt['year'].tolist()))}
    return out


# What backtest() measured on real gold candles with a $0.20 spread, trend filter on, one trade at a time
# (python manage.py scalp_backtest re-runs it). Shown to traders before they switch the fast scalper on.
MEASURED = {
    '5m': {'period': '2009–2026', 'trades': 46723, 'avg_r': -0.148, 'win_rate': 34.7, 'losing_years': '18 of 18'},
    '1m': {'period': '2021–2026', 'trades': 59998, 'avg_r': -0.136, 'win_rate': 34.9, 'losing_years': '6 of 6'},
}


def measured_text(tf):
    m = MEASURED.get(tf)
    if not m:
        return ''
    return (f"Tested on {m['trades']:,} past gold trades ({tf}, {m['period']}): {m['win_rate']}% won and the average trade lost "
            f"{abs(m['avg_r'])} × its risk after the spread. It lost money in {m['losing_years']} years. "
            f"Expect losses; it stops for the day after losing {DAILY_LOSS_R} trades' worth of risk.")


DAILY_LOSS_R = 4          # the fast scalper stops for the day after this many risk units lost
MAX_DAILY = 40            # fast-scalper entries per day and account
