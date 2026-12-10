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

7. Institutional footprints (store/institutional.py): liquidity sweeps, fair value gaps, order blocks, breaks of
   structure, premium / discount, session timing, round numbers, news-sized shock candles, month end. They are rules
   like any other and earn weight only if history pays them.

8. Market condition: every rule is also scored per regime (strong trend up / down, range, news-type volatility)
   and per session; live, a rule that lost money in the current condition does not vote.

9. Confluence setups: trigger × condition × session × bias (daily trend, discount / premium, the daily brain's
   side). Kept only with t ≥ 2 in train AND test, ≥ 0.04 R after costs in both, and positive in 60 % of years.

Measured on gold 2009-2026: the daily brain has an edge on unseen years; on 15m / 5m no single rule or setup beats
the spread on its own, but entries in the daily brain's direction lose half as much as entries against it, so
the scanner and AI Gold use the daily brain's side as their filter (chart_scanner._brain_read).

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


AI_DAILY_MIN = 0.2               # |daily ensemble score| that counts as a side


def ai_daily_bias(symbol, t):
    """For each candle time: the side of the daily brain's ensemble on the last daily candle that closed before
    that candle's day (+1 / -1 / 0). Zeros when there is no daily brain with weights."""
    t = np.asarray(t, dtype=np.int64)
    out = np.zeros(len(t))
    b = brain(symbol, '1d')
    d = H.load(symbol, '1d')
    w = {k: r['weight'] for k, r in ((b or {}).get('rules') or {}).items() if r.get('weight', 0) > 0}
    if not w or d is None or len(d['t']) < 300:
        return out
    fd = I.compute(d['o'], d['h'], d['l'], d['c'], d['v'], d['t'])
    Vd = I.votes(fd)
    score = sum(Vd[k] * wk for k, wk in w.items()) / sum(w.values())
    side = np.where(score > AI_DAILY_MIN, 1, np.where(score < -AI_DAILY_MIN, -1, 0))
    day_start = (t // 86400) * 86400
    j = np.searchsorted(np.asarray(d['t'], dtype=np.int64), day_start) - 1   # last daily candle that opened before today
    ok = j >= 0
    out[ok] = side[j[ok]]
    return out


REGIMES = ('trend_up', 'trend_down', 'range', 'wild')


def regime_of(f):
    """Market condition of every candle: strong trend up / down (ADX ≥ 22 and EMA 20 vs 50), range, or wild
    (range ≥ 2.5 × normal: news-type volatility)."""
    adx = np.nan_to_num(f.adx)
    up = (adx >= 22) & (f.ema20 > f.ema50)
    dn = (adx >= 22) & (f.ema20 < f.ema50)
    wild = np.nan_to_num((f.h - f.l) / np.where(f.atr > 0, f.atr, np.nan)) >= 2.5
    return np.where(wild, 'wild', np.where(up, 'trend_up', np.where(dn, 'trend_down', 'range'))).astype(object)


def session_of(t, tf):
    if tf not in INTRADAY or t is None:
        return None
    hour = (np.asarray(t) % 86400) // 3600
    sess = np.full(len(hour), 'Late', dtype=object)
    for a, b, name in SESSIONS:
        sess[(hour >= a) & (hour < b)] = name
    return sess


def _split_stats(r, ev, labels):
    out = {}
    for name in np.unique(labels[ev]) if ev.any() else []:
        st = _stats(r[ev & (labels == name)])
        if st['n'] >= 30:
            out[str(name)] = {'n': st['n'], 'avg_r': st['avg_r'], 'win': st['win']}
    return out


def condition_factor(rule, regime, session):
    """How much to trust a rule right now, from how it did in the same market condition and session."""
    k = 1.0
    for table, key in ((rule.get('by_regime') or {}, regime), (rule.get('by_session') or {}, session)):
        st = table.get(key) if key else None
        if st and st['n'] >= 40 and st['avg_r'] is not None:
            if st['avg_r'] <= 0:
                return 0.0                               # this rule lost money in this condition: it does not vote
            k *= min(1.5, 1 + st['avg_r'] * 2)
    return k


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

    regime = regime_of(f)
    session = session_of(d['t'], tf)
    if tf != '1d':
        V['ai_daily'] = ai_daily_bias(symbol, d['t'])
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
                      'weight': round(w, 3), 'by_regime': _split_stats(r, ev, regime),
                      'by_session': _split_stats(r, ev, session) if session is not None else {}}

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
        'setups': mine_setups(V, long_r, short_r, regime, session, years, split, horizon, tf),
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
        log(f'  {len(out["setups"])} confluence setups passed train + test + years')
        for st in out['setups'][:8]:
            log(f"    {describe_setup(st):70} test {st['test']['avg_r']:+.3f}R ({st['test']['n']}, win {st['test']['win']}%) · {st['pos_years']}/{st['years']} yrs")
        log(f'  {len(out["patterns"])} candle patterns kept · news events studied: {sum(v["n"] for v in out["news"].values())}')
        log(f'  done in {time.time() - t0:.1f}s → {brain_path(symbol, tf)}')
    return out


# ═══════════════════════════════════════════════════════════════
# CONFLUENCE SETUPS (how desks enter: a trigger + the right condition + the right hours + the right side)
# ═══════════════════════════════════════════════════════════════
SETUP_TRIGGERS = ('sweep_pd', 'sweep_asia', 'sweep_swing', 'fvg', 'order_block', 'bos', 'round_num', 'shock_follow',
                  'shock_fade', 'month_end', 'engulf', 'pin', 'star', 'inside_brk', 'three', 'marubozu', 'bb_revert',
                  'bb_break', 'kc_break', 'donchian', 'squeeze', 'rsi_zone', 'stoch', 'fisher', 'willr', 'cci',
                  'macd', 'ema9_21', 'supertrend', 'psar', 'tk_cross', 'golden')
SETUP_BIAS = ('any', 'htf', 'discount', 'ai_daily')   # nothing / daily trend / discount-premium / the daily brain's side
SETUP_T_MIN = 2.0                                    # t-statistic needed in BOTH train and test
SETUP_MIN_AVG = 0.04                                 # R per trade after costs, in both halves


def _t(x):
    x = x[np.isfinite(x)]
    if len(x) < 2 or x.std() == 0:
        return 0.0, len(x), float(x.mean()) if len(x) else 0.0
    return float(x.mean() / (x.std(ddof=1) / math.sqrt(len(x)))), len(x), float(x.mean())


def mine_setups(V, long_r, short_r, regime, session, years, split, horizon, tf, top=30):
    """Every trigger × market condition × session × bias; keep what made money after costs in train AND test,
    in most years, with a t-statistic ≥ 2 in both halves (with a few thousand combinations, about one lucky
    survivor is expected by chance, so the bar is high on purpose)."""
    n = len(long_r)
    min_test = 40 if tf in ('4h', '1d') else 80
    idx = np.arange(n)
    in_train, in_test = idx < split, idx >= split
    regs = ('any',) + REGIMES
    sess_list = ('any',) + tuple(x[2] for x in SESSIONS) if session is not None else ('any',)
    htf = np.sign(V.get('htf_trend', np.zeros(n)))
    disc = np.sign(V.get('discount', np.zeros(n)))
    aid = np.sign(V.get('ai_daily', np.zeros(n)))
    bias_arr = {'htf': htf, 'discount': disc, 'ai_daily': aid}
    reg_mask = {r: (np.ones(n, bool) if r == 'any' else regime == r) for r in regs}
    ses_mask = {x: (np.ones(n, bool) if x == 'any' else session == x) for x in sess_list}
    uy = np.unique(years)
    out = []
    for trig in SETUP_TRIGGERS:
        if trig not in V:
            continue
        side = np.where(V[trig] > SIGNAL_MIN, 1, np.where(V[trig] < -SIGNAL_MIN, -1, 0))
        fresh = (side != 0) & (side != np.r_[0, side[:-1]])
        if fresh.sum() < min_test:
            continue
        r_all = np.where(side > 0, long_r, short_r)
        for bias in SETUP_BIAS:
            if bias == 'ai_daily' and not aid.any():
                continue
            bmask = fresh if bias == 'any' else fresh & (bias_arr[bias] == side)
            for rg in regs:
                m1 = bmask & reg_mask[rg]
                if m1.sum() < min_test:
                    continue
                for ss in sess_list:
                    m = m1 & ses_mask[ss]
                    te = m & in_test
                    if te.sum() < min_test:
                        continue
                    t_te, n_te, a_te = _t(r_all[te])
                    if t_te < SETUP_T_MIN or a_te < SETUP_MIN_AVG:
                        continue
                    t_tr, n_tr, a_tr = _t(r_all[m & in_train])
                    if t_tr < SETUP_T_MIN or a_tr < SETUP_MIN_AVG or n_tr < min_test:
                        continue
                    yr = [float(np.nanmean(r_all[m & (years == y)])) for y in uy if (m & (years == y)).sum() >= 8]
                    pos = sum(1 for v in yr if v > 0)
                    if not yr or pos / len(yr) < 0.6:
                        continue
                    # long and short both pay? (one-sided edges in a 17-year gold bull market are mostly beta)
                    sides = {s_: _stats(r_all[m & (side == s_)]) for s_ in (1, -1)}
                    out.append({'trigger': trig, 'bias': bias, 'regime': rg, 'session': ss,
                                'train': _stats(r_all[m & in_train]), 'test': _stats(r_all[te]),
                                't_train': round(t_tr, 2), 't_test': round(t_te, 2), 'years': len(yr), 'pos_years': pos,
                                'long': sides[1], 'short': sides[-1]})
    # most specific duplicates of the same trigger add little: keep the best few per trigger
    out.sort(key=lambda x: -(min(x['t_train'], x['t_test']) * x['test']['avg_r']))
    per, kept = {}, []
    for st in out:
        if per.get(st['trigger'], 0) >= 3:
            continue
        per[st['trigger']] = per.get(st['trigger'], 0) + 1
        kept.append(st)
    return kept[:top]


BIAS_TEXT = {'any': '', 'htf': 'with the daily trend', 'discount': 'buying discount / selling premium',
             'ai_daily': "with the daily AI's side"}
REGIME_WORDS = {'any': '', 'trend_up': 'in a strong up-trend', 'trend_down': 'in a strong down-trend', 'range': 'in a range',
                'wild': 'on a news-type volatile candle'}


def describe_setup(st):
    name = I.RULES.get(st['trigger'], (st['trigger'],))[0]
    bits = [name, REGIME_WORDS.get(st['regime'], st['regime']), BIAS_TEXT.get(st['bias'], ''),
            f"{st['session']} session" if st['session'] != 'any' else '']
    return ', '.join(b for b in bits if b)


def matching_setups(b, V, i, regime_now, sess_now):
    """Brain setups whose trigger fired on candle i in the right condition: [(setup, side)]."""
    hits = []
    for st in (b or {}).get('setups') or []:
        v = V.get(st['trigger'])
        if v is None:
            continue
        side = 1 if v[i] > SIGNAL_MIN else -1 if v[i] < -SIGNAL_MIN else 0
        prev = 1 if v[i - 1] > SIGNAL_MIN else -1 if v[i - 1] < -SIGNAL_MIN else 0
        if not side or side == prev:
            continue
        if st['regime'] != 'any' and st['regime'] != regime_now:
            continue
        if st['session'] != 'any' and st['session'] != sess_now:
            continue
        if st['bias'] == 'htf' and np.sign(V['htf_trend'][i]) != side:
            continue
        if st['bias'] == 'discount' and np.sign(V['discount'][i]) != side:
            continue
        if st['bias'] == 'ai_daily' and ('ai_daily' not in V or np.sign(V['ai_daily'][i]) != side):
            continue
        hits.append((st, side))
    return hits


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
    regime_now = str(regime_of(f)[i])
    if tf != '1d' and any(st.get('bias') == 'ai_daily' for st in (b or {}).get('setups') or []):
        V['ai_daily'] = ai_daily_bias(symbol, [c['time'] for c in candles])
    sess_now = session_of(np.array([c['time'] for c in candles]), tf)
    sess_now = str(sess_now[i]) if sess_now is not None else None
    for r in rows:
        br = (b or {}).get('rules', {}).get(r['key']) or {}
        r['weight'] = round(weights.get(r['key'], 0.0) * condition_factor(br, regime_now, sess_now), 3) if learned else 1.0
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
    setups = [dict(st, side='BUY' if sd > 0 else 'SELL', text=describe_setup(st))
              for st, sd in matching_setups(b, V, i, regime_now, sess_now)]
    return {'score': round(float(score), 3), 'buy': buy, 'sell': sell, 'total': len(rows), 'learned': learned,
            'rows': rows, 'pattern': pattern, 'regime': regime_now, 'session': sess_now, 'setups': setups,
            'brain': ({'years': b['years'], 'candles': b['candles'], 'built_at': b['built_at'], 'baseline': b['baseline'],
                       'ensemble': b.get('ensemble'), 'news': b.get('news') or {}} if b else None)}


def build_all(log=print, tfs=('1d', '4h', '1h', '15m')):
    """Daily first: the other brains use the daily brain's side (ai_daily_bias)."""
    done = []
    rows = sorted(H.coverage(), key=lambda r: tfs.index(r['tf']) if r['tf'] in tfs else 99)
    for row in rows:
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
