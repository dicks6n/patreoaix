# store/research.py
"""
How the AI reads history: every candle, every indicator, every news release, then keeps only what worked.

build(symbol, tf) reads the stored history (store/history.py) and writes a "brain" (history/brain_<SYM>_<tf>.json):

1. Candle by candle. For every candle i the engine knows its open, high, low, close, volume, body, wicks, range,
   session and every indicator vote (store/indicators.py) — computed only from candles up to i (no look-ahead).

2. Outcome of a trade taken at the next candle's open, for both sides:
       target 1.5 × ATR, stop 1 × ATR, at most H candles; if neither is touched, the close after H candles.
   Result in R (1 R = the risk to the stop), minus the spread (and a slippage allowance), so a rule must beat costs.

3. Every indicator rule is scored on its own signals (a fresh signal, or once every H candles while it persists,
   so one long trend is not counted a thousand times):
       train = the oldest 70 % of the history, test = the newest 30 % it never saw, plus a result per year.
   A rule earns weight only if it made money in train AND in test, with enough trades. Most do not: that is
   the honest result, and those rules get weight 0 so they stop voting.

4. The ensemble: all rules together, weighted by what they earned, is tested on the test years too.

5. Candle patterns: candle direction × body size × where it closed × range vs normal × session (× volume when the
   market has volume) → what the next candle and the next 3 did. Kept only when the edge is statistically clear
   (z ≥ 2.5) and points the same way in both halves of the history.

6. News candles (NFP, CPI, PPI, FOMC …, from news_history): the first candle after the release — how big it is
   compared with normal, and how often price kept going its way after 3 / 6 / 12 candles, overall and after a
   beat or a miss of the forecast.

Past results do not guarantee future ones; the brain says how often things happened, never that they will.
"""
import json
import logging
import math
import os
import time
from datetime import datetime, timezone as dt_tz

import numpy as np

from . import history as H
from . import indicators as I

logger = logging.getLogger(__name__)

TP_ATR, SL_ATR = 1.5, 1.0
HORIZON = {'1m': 30, '5m': 24, '15m': 20, '30m': 16, '1h': 20, '4h': 15, '1d': 10}
SIGNAL_MIN = 0.3                  # |vote| that counts as a signal
TRAIN_SHARE = 0.7
MIN_TEST_TRADES = 40
SLIPPAGE_SPREADS = 0.5            # extra cost on top of the spread, in spreads (news / fast markets fill worse)
INTRADAY = {'1m', '5m', '15m', '30m', '1h'}


def brain_path(symbol, tf):
    return os.path.join(H.folder(), f'brain_{symbol.upper()}_{tf}.json')


_CACHE = {}


def brain(symbol, tf):
    """The saved brain (cached until the file changes) or None."""
    p = brain_path(symbol, tf)
    try:
        m = os.path.getmtime(p)
    except OSError:
        return None
    hit = _CACHE.get(p)
    if hit and hit[0] == m:
        return hit[1]
    with open(p, encoding='utf-8') as fh:
        b = json.load(fh)
    _CACHE[p] = (m, b)
    return b


def _cost_price(symbol):
    try:
        from . import mt5_service as m
        spec = m.SPECS[symbol]
        return float(spec.spread * spec.point) * (1 + SLIPPAGE_SPREADS)
    except Exception:
        return 0.0


# ═══════════════════════════════════════════════════════════════
# OUTCOMES
# ═══════════════════════════════════════════════════════════════
def outcomes(f, horizon, cost):
    """(long_R, short_R) for a trade opened at the next candle's open; NaN where it cannot be known yet."""
    o, h, l, c, atr, n = f.o, f.h, f.l, f.c, f.atr, f.n
    long_r, short_r = np.full(n, np.nan), np.full(n, np.nan)
    last = n - horizon - 1
    if last <= 0:
        return long_r, short_r
    idx = np.arange(last)
    entry, a = o[idx + 1], atr[idx]
    ok = np.isfinite(a) & (a > 0)
    a = np.where(ok, a, 1.0)
    l_done, s_done = np.zeros(last, bool), np.zeros(last, bool)
    lr, sr = np.zeros(last), np.zeros(last)
    for k in range(1, horizon + 1):
        hi, lo = h[idx + k], l[idx + k]
        l_sl = ~l_done & (lo <= entry - SL_ATR * a)          # both in one candle: the stop counts first
        l_tp = ~l_done & ~l_sl & (hi >= entry + TP_ATR * a)
        lr[l_sl], lr[l_tp] = -SL_ATR, TP_ATR
        l_done |= l_sl | l_tp
        s_sl = ~s_done & (hi >= entry + SL_ATR * a)
        s_tp = ~s_done & ~s_sl & (lo <= entry - TP_ATR * a)
        sr[s_sl], sr[s_tp] = -SL_ATR, TP_ATR
        s_done |= s_sl | s_tp
    end_px = c[idx + horizon]
    lr[~l_done] = np.clip((end_px - entry)[~l_done] / a[~l_done], -SL_ATR, TP_ATR)
    sr[~s_done] = np.clip((entry - end_px)[~s_done] / a[~s_done], -SL_ATR, TP_ATR)
    cost_r = cost / a
    long_r[idx] = np.where(ok, lr / SL_ATR - cost_r, np.nan)
    short_r[idx] = np.where(ok, sr / SL_ATR - cost_r, np.nan)
    return long_r, short_r


def _stats(r):
    r = r[np.isfinite(r)]
    if not len(r):
        return {'n': 0, 'win': None, 'avg_r': None, 'pf': None}
    gain, loss = r[r > 0].sum(), -r[r < 0].sum()
    return {'n': int(len(r)), 'win': round(float(np.mean(r > 0)) * 100, 1), 'avg_r': round(float(r.mean()), 3),
            'pf': round(float(gain / loss), 2) if loss > 0 else None}


def _events(side, horizon):
    """Fresh signals, plus one sample every `horizon` candles while a signal persists."""
    prev = np.r_[0, side[:-1]]
    tick = (np.arange(len(side)) % horizon) == 0
    return (side != 0) & ((side != prev) | tick)


def _years(t):
    return np.array([datetime.fromtimestamp(int(x), dt_tz.utc).year for x in t]) if len(t) else np.array([])


# ═══════════════════════════════════════════════════════════════
# BUILD
# ═══════════════════════════════════════════════════════════════
def build(symbol, tf, log=print, max_bars=None):
    symbol = symbol.upper()
    d = H.load(symbol, tf)
    if d is None or len(d['t']) < 1000:
        raise ValueError(f'Not enough {symbol} {tf} history (need 1,000+ candles). Run: python manage.py history --backfill {symbol} --tf {tf}')
    if max_bars:
        d = {k: v[-max_bars:] for k, v in d.items()}
    t0 = time.time()
    f = I.compute(d['o'], d['h'], d['l'], d['c'], d['v'], d['t'])
    V = I.votes(f)
    horizon = HORIZON.get(tf, 20)
    cost = _cost_price(symbol)
    long_r, short_r = outcomes(f, horizon, cost)
    n = f.n
    split = int(n * TRAIN_SHARE)
    years = _years(d['t'])
    if log:
        log(f'{symbol} {tf}: {n} candles {datetime.fromtimestamp(int(d["t"][0]), dt_tz.utc):%Y-%m-%d} → '
            f'{datetime.fromtimestamp(int(d["t"][-1]), dt_tz.utc):%Y-%m-%d}, indicators in {time.time() - t0:.1f}s')

    # baseline: what any random entry made (both sides, every H candles)
    sample = np.arange(60, n, horizon)
    base = _stats(np.r_[long_r[sample], short_r[sample]])

    rules = {}
    for key, (name, group, needs_vol) in I.RULES.items():
        if needs_vol and not f.has_vol:
            rules[key] = {'name': name, 'group': group, 'weight': 0.0, 'skipped': 'no volume'}
            continue
        side = np.where(V[key] > SIGNAL_MIN, 1, np.where(V[key] < -SIGNAL_MIN, -1, 0))
        ev = _events(side, horizon)
        r = np.where(side > 0, long_r, short_r)
        tr_m, te_m = ev.copy(), ev.copy()
        tr_m[split:] = False
        te_m[:split] = False
        train, test = _stats(r[tr_m]), _stats(r[te_m])
        by_year = {}
        for y in np.unique(years[ev]) if ev.any() else []:
            s = _stats(r[ev & (years == y)])
            if s['n'] >= 10:
                by_year[int(y)] = s['avg_r']
        pos_years = sum(1 for v in by_year.values() if v > 0)
        w = 0.0
        if (test['n'] >= MIN_TEST_TRADES and train['n'] >= MIN_TEST_TRADES and test['avg_r'] is not None
                and train['avg_r'] > 0.01 and test['avg_r'] > 0.01):
            w = min(1.0, train['avg_r'] / 0.15) * min(1.0, math.sqrt(test['n'] / 300))
            if by_year:
                w *= 0.5 + 0.5 * pos_years / len(by_year)
        rules[key] = {'name': name, 'group': group, 'train': train, 'test': test, 'by_year': by_year,
                      'weight': round(w, 3)}

    # ensemble (weights learned above) on the test years
    wsum = sum(r['weight'] for r in rules.values()) or 0
    ens = None
    if wsum > 0:
        score = sum(V[k] * r['weight'] for k, r in rules.items() if r['weight'] > 0) / wsum
        side = np.where(score > 0.35, 1, np.where(score < -0.35, -1, 0))
        ev = _events(side, horizon)
        r = np.where(side > 0, long_r, short_r)
        te = ev.copy(); te[:split] = False
        tr = ev.copy(); tr[split:] = False
        ens = {'threshold': 0.35, 'train': _stats(r[tr]), 'test': _stats(r[te])}

    out = {
        'symbol': symbol, 'tf': tf, 'built_at': datetime.now(dt_tz.utc).isoformat(timespec='seconds'),
        'candles': int(n), 'from': int(d['t'][0]), 'to': int(d['t'][-1]),
        'years': round((int(d['t'][-1]) - int(d['t'][0])) / 31557600, 1),
        'has_volume': bool(f.has_vol), 'horizon': horizon, 'tp_atr': TP_ATR, 'sl_atr': SL_ATR,
        'cost_price': cost, 'split_at': int(d['t'][split]), 'baseline': base,
        'rules': rules, 'ensemble': ens,
        'patterns': candle_patterns(f, d['t'], tf, cost, split),
        'news': news_candles(symbol, tf, f, d['t']),
    }
    with open(brain_path(symbol, tf) + '.tmp', 'w', encoding='utf-8') as fh:
        json.dump(out, fh)
    os.replace(brain_path(symbol, tf) + '.tmp', brain_path(symbol, tf))
    if log:
        good = sorted(((k, r) for k, r in rules.items() if r['weight'] > 0), key=lambda kr: -kr[1]['weight'])
        log(f'  baseline (random entries): {base["avg_r"]}R · {len(good)} of {len(rules)} rules earned weight'
            + (f' · ensemble test {ens["test"]["avg_r"]}R over {ens["test"]["n"]} trades' if ens else ''))
        for k, r in good[:10]:
            log(f"    {r['name']:42} w {r['weight']:.2f} · train {r['train']['avg_r']:+.3f}R ({r['train']['n']}) · "
                f"test {r['test']['avg_r']:+.3f}R ({r['test']['n']}, win {r['test']['win']}%)")
        log(f'  {len(out["patterns"])} candle patterns kept · news events studied: {sum(v["n"] for v in out["news"].values())}')
        log(f'  done in {time.time() - t0:.1f}s → {brain_path(symbol, tf)}')
    return out


# ═══════════════════════════════════════════════════════════════
# CANDLE PATTERNS (single candle → next candles)
# ═══════════════════════════════════════════════════════════════
SESSIONS = ((0, 7, 'Asia'), (7, 12, 'London'), (12, 17, 'New York'), (17, 24, 'Late'))


def candle_features(f, t, tf, i=None):
    """Feature key(s) of candle(s): 'bull|big|top|wide|London' (+ '|vol' on volume spikes)."""
    idx = np.arange(f.n) if i is None else np.array([i])
    body_pct = np.nan_to_num(f.body_pct[idx])
    direction = np.where(body_pct < 0.1, 'doji', np.where(f.c[idx] > f.o[idx], 'bull', 'bear'))
    size = np.where(body_pct >= 0.7, 'big', np.where(body_pct < 0.4, 'small', 'mid'))
    clv = np.nan_to_num(f.clv[idx])
    where = np.where(clv > 0.33, 'top', np.where(clv < -0.33, 'bottom', 'middle'))
    rr = np.nan_to_num((f.h[idx] - f.l[idx]) / np.where(f.atr[idx] > 0, f.atr[idx], np.nan), nan=1)
    rng = np.where(rr > 1.5, 'wide', np.where(rr < 0.7, 'quiet', 'normal'))
    parts = [direction, size, where, rng]
    if tf in INTRADAY and t is not None:
        hour = (np.asarray(t)[idx] % 86400) // 3600
        sess = np.full(len(idx), 'Late', dtype=object)
        for a, b, name in SESSIONS:
            sess[(hour >= a) & (hour < b)] = name
        parts.append(sess)
    keys = np.array(['|'.join(x) for x in zip(*parts)], dtype=object)
    if f.has_vol:
        spike = np.nan_to_num(f.vol_ratio[idx]) > 1.8
        keys = np.where(spike, keys + '|vol', keys)
    return keys if i is None else keys[0]


def candle_patterns(f, t, tf, cost, split, min_n=150, top=40):
    n = f.n
    if n < 500:
        return []
    keys = candle_features(f, t, tf)
    a = np.where(f.atr > 0, f.atr, np.nan)
    nxt = np.full(n, np.nan); nxt3 = np.full(n, np.nan)
    nxt[:-1] = (f.c[1:] - f.o[1:]) / a[:-1]
    nxt3[:-3] = (f.c[3:] - f.o[1:-2]) / a[:-3]
    cost_r = np.nan_to_num(cost / a)
    valid = np.isfinite(nxt3) & (np.arange(n) >= 60)
    out = []
    for key in np.unique(keys[valid]):
        m = valid & (keys == key)
        cnt = int(m.sum())
        if cnt < min_n:
            continue
        up = float(np.mean(nxt[m] > 0))
        z = (up - 0.5) / math.sqrt(0.25 / cnt)
        mean3 = float(np.nanmean(nxt3[m]))
        h1, h2 = m.copy(), m.copy()
        h1[split:] = False; h2[:split] = False
        if h1.sum() < 30 or h2.sum() < 30:
            continue
        m1, m2 = float(np.nanmean(nxt3[h1])), float(np.nanmean(nxt3[h2]))
        if abs(z) < 2.5 or np.sign(m1) != np.sign(m2) or np.sign(m1) != np.sign(mean3):
            continue
        net = abs(mean3) - float(np.nanmean(cost_r[m]))
        if net <= 0:
            continue
        out.append({'key': key, 'n': cnt, 'next_up': round(up * 100, 1), 'z': round(z, 1),
                    'next3_atr': round(mean3, 3), 'train_next3': round(m1, 3), 'test_next3': round(m2, 3),
                    'side': 'BUY' if mean3 > 0 else 'SELL', 'net_atr': round(net, 3)})
    out.sort(key=lambda x: -abs(x['z']) * x['net_atr'])
    return out[:top]


def describe_pattern(key):
    parts = key.split('|')
    d = {'bull': 'bullish', 'bear': 'bearish', 'doji': 'doji'}.get(parts[0], parts[0])
    words = [f'{parts[1]} {d} candle', f'closed at the {parts[2]}', f'{parts[3]} range']
    if len(parts) > 4 and parts[4] != 'vol':
        words.append(f'{parts[4]} session')
    if parts[-1] == 'vol':
        words.append('volume spike')
    return ', '.join(words)


# ═══════════════════════════════════════════════════════════════
# NEWS CANDLES
# ═══════════════════════════════════════════════════════════════
def news_candles(symbol, tf, f, t):
    """First candle after each release in news_history and what followed (only for intraday timeframes)."""
    if tf not in INTRADAY:
        return {}
    try:
        from .models import EconEvent
        ccys = {symbol[:3], symbol[3:6], 'USD'}           # gold / indices react to US data too
        events = list(EconEvent.objects.filter(currency__in=ccys).exclude(key='')
                      .values_list('key', 'when', 'actual', 'forecast'))
    except Exception:
        return {}
    gran = H.TF_SEC[tf]
    t = np.asarray(t)
    out = {}
    for key, when, actual, forecast in events:
        e = int(when.timestamp())
        i = int(np.searchsorted(t, e))
        if i >= f.n - 13 or i < 20 or t[i] - e >= gran or not (f.atr[i - 1] > 0):
            continue
        first = f.c[i] - f.o[i]
        size = (f.h[i] - f.l[i]) / f.atr[i - 1]
        sgn = 1 if first > 0 else -1 if first < 0 else 0
        if not sgn:
            continue
        cont = {k: (1 if (f.c[i + k] - f.c[i]) * sgn > 0 else 0) for k in (3, 6, 12)}
        surprise = None
        if actual is not None and forecast is not None and actual != forecast:
            surprise = 'beat' if actual > forecast else 'miss'
        s = out.setdefault(key, {'n': 0, 'up': 0, 'size': [], 'cont3': 0, 'cont6': 0, 'cont12': 0,
                                 'beat': {'n': 0, 'up': 0}, 'miss': {'n': 0, 'up': 0}})
        s['n'] += 1
        s['up'] += first > 0
        s['size'].append(float(size))
        for k in (3, 6, 12):
            s[f'cont{k}'] += cont[k]
        if surprise:
            s[surprise]['n'] += 1
            s[surprise]['up'] += first > 0
    final = {}
    for key, s in out.items():
        if s['n'] < 5:
            continue
        final[key] = {'n': s['n'], 'first_up': round(s['up'] / s['n'] * 100), 'size_atr': round(float(np.median(s['size'])), 2),
                      'cont3': round(s['cont3'] / s['n'] * 100), 'cont6': round(s['cont6'] / s['n'] * 100),
                      'cont12': round(s['cont12'] / s['n'] * 100),
                      'beat_up': round(s['beat']['up'] / s['beat']['n'] * 100) if s['beat']['n'] >= 3 else None,
                      'miss_up': round(s['miss']['up'] / s['miss']['n'] * 100) if s['miss']['n'] >= 3 else None,
                      'beat_n': s['beat']['n'], 'miss_n': s['miss']['n']}
    return final


# ═══════════════════════════════════════════════════════════════
# LIVE READ (used by the scanner)
# ═══════════════════════════════════════════════════════════════
def live_read(symbol, tf, candles):
    """All indicators on the latest closed candle, weighted by the brain when there is one."""
    if len(candles) < 80:
        return None
    candles = candles[:-1]                              # the last candle is still forming
    f = I.from_candles(candles)
    V = I.votes(f)
    i = f.n - 1
    rows = I.explain(f, V, i)
    b = brain(symbol, tf)
    weights = {k: r.get('weight', 0) for k, r in (b or {}).get('rules', {}).items()} if b else {}
    learned = bool(b and sum(weights.values()) > 0)
    for r in rows:
        br = (b or {}).get('rules', {}).get(r['key']) or {}
        r['weight'] = weights.get(r['key'], 0.0) if learned else 1.0
        r['test'] = br.get('test')
    active = [r for r in rows if r['weight'] > 0 and r['text'] != 'no volume on this market']
    wsum = sum(r['weight'] for r in active) or 1
    score = sum(r['vote'] * r['weight'] for r in active) / wsum
    buy = sum(1 for r in rows if r['vote'] > 0.15)
    sell = sum(1 for r in rows if r['vote'] < -0.15)
    pattern = None
    if b and b.get('patterns'):
        key = candle_features(f, np.array([c['time'] for c in candles]), tf, i)
        pattern = next((p for p in b['patterns'] if p['key'] == key), None)
        if pattern:
            pattern = dict(pattern, text=describe_pattern(key))
    return {'score': round(float(score), 3), 'buy': buy, 'sell': sell, 'total': len(rows), 'learned': learned,
            'rows': rows, 'pattern': pattern,
            'brain': ({'years': b['years'], 'candles': b['candles'], 'built_at': b['built_at'], 'baseline': b['baseline'],
                       'ensemble': b.get('ensemble'), 'news': b.get('news') or {}} if b else None)}


def build_all(log=print, tfs=('15m', '1h', '4h', '1d')):
    done = []
    for row in H.coverage():
        if row['tf'] in tfs and row['bars'] >= 1000:
            try:
                build(row['symbol'], row['tf'], log=log)
                done.append(f"{row['symbol']} {row['tf']}")
            except Exception as e:
                logger.warning(f"research {row['symbol']} {row['tf']}: {e}")
    return done


def safe_weekly():
    """Background: rebuild every brain once a week (after the history update)."""
    from django.core.cache import cache
    if not cache.add('research:weekly', 1, 7 * 86400):
        return []
    try:
        return build_all(log=None)
    except Exception as e:
        logger.warning(f'research rebuild failed: {e}')
        return []
