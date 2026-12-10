# store/indicators.py
"""
Every indicator the scanner reads, computed on whole arrays at once (numpy), so the same code serves
  • the live scanner (one vote per indicator on the last closed candle), and
  • the research engine (store/research.py), which scores every indicator on every candle of years of history.

compute(o, h, l, c, v)  → Frame: all indicator series
votes(frame)            → {rule key: array of votes in [-1, 1]}   +1 = buy, -1 = sell, 0 = no opinion
explain(frame, i)       → [{key, name, group, vote, text}] for candle i (what each indicator sees, in words)

Rules are deliberately simple and standard (how traders read each indicator). Which of them actually work on a
market and timeframe is not assumed: research.py measures it on history and gives each rule a weight.
Volume rules switch themselves off when the market has no volume (spot forex / gold from most feeds).
"""
import math

import numpy as np

NAN = np.nan


# ═══════════════════════════════════════════════════════════════
# BUILDING BLOCKS
# ═══════════════════════════════════════════════════════════════
def _f(a):
    return np.asarray(a, dtype=float)


def shift(a, n=1):
    out = np.full_like(a, NAN)
    if n > 0:
        out[n:] = a[:-n]
    elif n < 0:
        out[:n] = a[-n:]
    else:
        out[:] = a
    return out


def sma(a, n):
    a = _f(a)
    out = np.full_like(a, NAN)
    if len(a) < n:
        return out
    cs = np.cumsum(np.insert(np.nan_to_num(a), 0, 0.0))
    out[n - 1:] = (cs[n:] - cs[:-n]) / n
    return out


try:
    from scipy.signal import lfilter as _lfilter
except Exception:                                        # scipy missing: plain loop
    _lfilter = None


def _smooth(a, n, k):
    """y[i] = y[i-1] + k (x[i] - y[i-1]), seeded with the mean of the first n values (NaN inputs carry forward)."""
    a = _f(a)
    out = np.full_like(a, NAN)
    if len(a) < n:
        return out
    seed = np.nanmean(a[:n])
    x = a[n:]
    out[n - 1] = seed
    if _lfilter is not None and len(x) and not np.isnan(x).any():
        y, _ = _lfilter([k], [1, -(1 - k)], x, zi=[(1 - k) * seed])
        out[n:] = y
    else:                                               # gaps (NaN) hold the last value: exact loop
        for i in range(n, len(a)):
            out[i] = out[i - 1] if math.isnan(a[i]) else out[i - 1] + k * (a[i] - out[i - 1])
    return out


def ema(a, n):
    return _smooth(a, n, 2.0 / (n + 1))


def rma(a, n):
    """Wilder's smoothing."""
    return _smooth(a, n, 1.0 / n)


def wma(a, n):
    a = _f(a)
    out = np.full_like(a, NAN)
    if len(a) < n:
        return out
    w = np.arange(1, n + 1, dtype=float)
    win = np.lib.stride_tricks.sliding_window_view(a, n)
    out[n - 1:] = win @ w / w.sum()
    return out


def rolling(a, n, fn):
    a = _f(a)
    out = np.full_like(a, NAN)
    if len(a) < n:
        return out
    out[n - 1:] = fn(np.lib.stride_tricks.sliding_window_view(a, n), axis=1)
    return out


def highest(a, n):
    return rolling(a, n, np.max)


def lowest(a, n):
    return rolling(a, n, np.min)


def stdev(a, n):
    return rolling(a, n, np.std)


def true_range(h, l, c):
    pc = shift(c)
    tr = np.maximum(h - l, np.maximum(np.abs(h - pc), np.abs(l - pc)))
    tr[0] = h[0] - l[0]
    return tr


def slope(a, n):
    """Linear-regression slope over n bars (per bar)."""
    a = _f(a)
    out = np.full_like(a, NAN)
    if len(a) < n:
        return out
    x = np.arange(n, dtype=float)
    x -= x.mean()
    win = np.lib.stride_tricks.sliding_window_view(a, n)
    out[n - 1:] = (win - win.mean(axis=1, keepdims=True)) @ x / (x @ x)
    return out


def cross_up(a, b):
    return (a > b) & (shift(a) <= shift(b))


def cross_dn(a, b):
    return (a < b) & (shift(a) >= shift(b))


def sgn(x):
    return np.sign(np.nan_to_num(x))


# ═══════════════════════════════════════════════════════════════
# ALL INDICATORS
# ═══════════════════════════════════════════════════════════════
class Frame(dict):
    """dict of arrays + the raw OHLCV (attribute access: f.c, f.atr …)."""
    __getattr__ = dict.__getitem__


def compute(o, h, l, c, v=None, t=None):
    with np.errstate(divide='ignore', invalid='ignore'):
        return _compute(o, h, l, c, v, t)


def _compute(o, h, l, c, v=None, t=None):
    o, h, l, c = _f(o), _f(h), _f(l), _f(c)
    n = len(c)
    v = _f(v) if v is not None and len(v) == n else np.zeros(n)
    has_vol = bool(np.nansum(v > 0) > n * 0.8)
    f = Frame(o=o, h=h, l=l, c=c, v=v, n=n, has_vol=has_vol, t=(np.asarray(t, dtype=np.int64) if t is not None else None))
    hl2, hlc3 = (h + l) / 2, (h + l + c) / 3
    tr = true_range(h, l, c)
    f['atr'] = rma(tr, 14)
    f['tr'] = tr
    # moving averages
    for p in (9, 20, 21, 50, 100, 200):
        f[f'ema{p}'] = ema(c, p)
    for p in (20, 50, 100, 200):
        f[f'sma{p}'] = sma(c, p)
    hma_half, hma_full = wma(c, 10), wma(c, 20)
    f['hma'] = wma(2 * hma_half - hma_full, int(math.sqrt(20)))
    e1 = ema(c, 20); e2 = ema(np.nan_to_num(e1, nan=c[0]), 20); e3 = ema(np.nan_to_num(e2, nan=c[0]), 20)
    f['dema'], f['tema'] = 2 * e1 - e2, 3 * e1 - 3 * e2 + e3
    # KAMA (10, 2, 30)
    change = np.abs(c - shift(c, 10))
    vol = rolling(np.abs(c - shift(c)), 10, np.sum)
    er = np.where(vol > 0, change / vol, 0)
    sc = (er * (2 / 3 - 2 / 31) + 2 / 31) ** 2
    kama = np.full(n, NAN)
    if n > 11:
        kama[10] = c[10]
        for i in range(11, n):
            s = sc[i] if not math.isnan(sc[i]) else 0
            kama[i] = kama[i - 1] + s * (c[i] - kama[i - 1])
    f['kama'] = kama
    # MACD / PPO / TRIX / KST / Coppock / DPO
    f['macd'] = ema(c, 12) - ema(c, 26)
    f['macd_sig'] = ema(np.nan_to_num(f['macd']), 9)
    f['macd_hist'] = f['macd'] - f['macd_sig']
    f['ppo'] = np.where(ema(c, 26) != 0, f['macd'] / ema(c, 26) * 100, NAN)
    t1 = ema(c, 15); t2 = ema(np.nan_to_num(t1, nan=c[0]), 15); t3 = ema(np.nan_to_num(t2, nan=c[0]), 15)
    f['trix'] = (t3 - shift(t3)) / shift(t3) * 10000
    roc = lambda p: (c - shift(c, p)) / shift(c, p) * 100
    f['roc12'], f['mom10'] = roc(12), c - shift(c, 10)
    f['kst'] = sma(roc(10), 10) + 2 * sma(roc(15), 10) + 3 * sma(roc(20), 10) + 4 * sma(roc(30), 15)
    f['kst_sig'] = sma(np.nan_to_num(f['kst']), 9)
    f['coppock'] = wma(np.nan_to_num(roc(14) + roc(11)), 10)
    f['dpo'] = c - shift(sma(c, 20), 11)
    # RSI family
    d = c - shift(c)
    up, dn = rma(np.where(d > 0, d, 0), 14), rma(np.where(d < 0, -d, 0), 14)
    f['rsi'] = np.where(dn == 0, 100, 100 - 100 / (1 + up / np.where(dn == 0, 1, dn)))
    rsi = f['rsi']
    lo14, hi14 = lowest(rsi, 14), highest(rsi, 14)
    f['stochrsi'] = np.where(hi14 - lo14 > 0, (rsi - lo14) / (hi14 - lo14) * 100, 50)
    # Connors RSI (3, 2, 100)
    up3, dn3 = rma(np.where(d > 0, d, 0), 3), rma(np.where(d < 0, -d, 0), 3)
    rsi3 = np.where(dn3 == 0, 100, 100 - 100 / (1 + up3 / np.where(dn3 == 0, 1, dn3)))
    streak = np.zeros(n)
    for i in range(1, n):
        streak[i] = (streak[i - 1] + 1 if streak[i - 1] > 0 else 1) if d[i] > 0 else (streak[i - 1] - 1 if streak[i - 1] < 0 else -1) if d[i] < 0 else 0
    ds = streak - shift(streak)
    su, sd = rma(np.where(ds > 0, ds, 0), 2), rma(np.where(ds < 0, -ds, 0), 2)
    rsi_s = np.where(sd == 0, 100, 100 - 100 / (1 + su / np.where(sd == 0, 1, sd)))
    pct = np.full(n, NAN)
    r1 = np.nan_to_num((c - shift(c)) / shift(c))
    if n > 101:
        win = np.lib.stride_tricks.sliding_window_view(r1, 101)          # 100 past returns + today
        pct[100:] = np.mean(win[:, :-1] < win[:, -1:], axis=1) * 100
    f['crsi'] = (rsi3 + rsi_s + pct) / 3
    f['cmo'] = np.where(up + dn > 0, (up - dn) / (up + dn) * 100, 0)
    # Stochastic, Williams %R, CCI, Ultimate, TSI, Fisher
    ll, hh = lowest(l, 14), highest(h, 14)
    k = np.where(hh - ll > 0, (c - ll) / (hh - ll) * 100, 50)
    f['stoch_k'] = sma(k, 3)
    f['stoch_d'] = sma(np.nan_to_num(f['stoch_k'], nan=50), 3)
    f['willr'] = np.where(hh - ll > 0, (hh - c) / (hh - ll) * -100, -50)
    md = rolling(hlc3, 20, lambda w, axis: np.mean(np.abs(w - w.mean(axis=1, keepdims=True)), axis=1))
    f['cci'] = np.where(md > 0, (hlc3 - sma(hlc3, 20)) / (0.015 * md), 0)
    bp = c - np.minimum(l, shift(c)); trr = np.maximum(h, shift(c)) - np.minimum(l, shift(c))
    avg = lambda p: rolling(bp, p, np.sum) / np.where(rolling(trr, p, np.sum) > 0, rolling(trr, p, np.sum), 1)
    f['uo'] = 100 * (4 * avg(7) + 2 * avg(14) + avg(28)) / 7
    m1 = ema(np.nan_to_num(d), 25); m2 = ema(np.nan_to_num(m1), 13)
    a1 = ema(np.abs(np.nan_to_num(d)), 25); a2 = ema(np.nan_to_num(a1), 13)
    f['tsi'] = np.where(a2 > 0, m2 / a2 * 100, 0)
    f['tsi_sig'] = ema(np.nan_to_num(f['tsi']), 7)
    hh9, ll9 = highest(hl2, 9), lowest(hl2, 9)
    x = np.where(hh9 - ll9 > 0, 2 * ((hl2 - ll9) / (hh9 - ll9) - 0.5), 0)
    fish = np.zeros(n); val = np.zeros(n)
    for i in range(1, n):
        xv = 0 if math.isnan(x[i]) else x[i]
        val[i] = max(-0.999, min(0.999, 0.66 * xv + 0.67 * val[i - 1]))
        fish[i] = 0.5 * math.log((1 + val[i]) / (1 - val[i])) + 0.5 * fish[i - 1]
    f['fisher'], f['fisher_sig'] = fish, shift(fish)
    # Awesome / Accelerator
    f['ao'] = sma(hl2, 5) - sma(hl2, 34)
    f['ac'] = f['ao'] - sma(np.nan_to_num(f['ao']), 5)
    # trend strength: ADX / DI, Aroon, Vortex, Choppiness
    upm, dnm = h - shift(h), shift(l) - l
    pdm = np.where((upm > dnm) & (upm > 0), upm, 0); mdm = np.where((dnm > upm) & (dnm > 0), dnm, 0)
    atr14 = rma(tr, 14)
    f['pdi'] = 100 * rma(pdm, 14) / np.where(atr14 > 0, atr14, 1)
    f['mdi'] = 100 * rma(mdm, 14) / np.where(atr14 > 0, atr14, 1)
    dx = 100 * np.abs(f['pdi'] - f['mdi']) / np.where(f['pdi'] + f['mdi'] > 0, f['pdi'] + f['mdi'], 1)
    f['adx'] = rma(np.nan_to_num(dx), 14)
    win = 25
    if n >= win + 1:
        hw = np.lib.stride_tricks.sliding_window_view(h, win + 1); lw = np.lib.stride_tricks.sliding_window_view(l, win + 1)
        au = np.full(n, NAN); ad = np.full(n, NAN)
        au[win:] = (np.argmax(hw, axis=1)) / win * 100
        ad[win:] = (np.argmin(lw, axis=1)) / win * 100
        f['aroon_up'], f['aroon_dn'] = au, ad
    else:
        f['aroon_up'] = f['aroon_dn'] = np.full(n, NAN)
    vmp, vmm = np.abs(h - shift(l)), np.abs(l - shift(h))
    s14 = rolling(tr, 14, np.sum)
    f['vi_p'], f['vi_m'] = rolling(vmp, 14, np.sum) / s14, rolling(vmm, 14, np.sum) / s14
    rng14 = highest(h, 14) - lowest(l, 14)
    f['chop'] = 100 * np.log10(np.where(rng14 > 0, s14 / rng14, 1)) / math.log10(14)
    # Bollinger, Keltner, Donchian, squeeze, Mass index
    mid, sd20 = sma(c, 20), stdev(c, 20)
    f['bb_up'], f['bb_lo'], f['bb_mid'] = mid + 2 * sd20, mid - 2 * sd20, mid
    f['bb_pct'] = np.where(4 * sd20 > 0, (c - f['bb_lo']) / (4 * sd20), 0.5)
    f['bb_width'] = np.where(mid > 0, 4 * sd20 / mid, 0)
    kmid = ema(c, 20)
    f['kc_up'], f['kc_lo'] = kmid + 1.5 * atr14, kmid - 1.5 * atr14
    f['squeeze'] = (f['bb_up'] < f['kc_up']) & (f['bb_lo'] > f['kc_lo'])
    f['dc_up'], f['dc_lo'] = shift(highest(h, 20)), shift(lowest(l, 20))
    f['sqz_mom'] = slope(c - (((highest(h, 20) + lowest(l, 20)) / 2 + sma(c, 20)) / 2), 20)
    e9 = ema(h - l, 9); e99 = ema(np.nan_to_num(e9), 9)
    f['mass'] = rolling(np.where(e99 > 0, e9 / e99, 1), 25, np.sum)
    # Ichimoku (9, 26, 52)
    f['tenkan'] = (highest(h, 9) + lowest(l, 9)) / 2
    f['kijun'] = (highest(h, 26) + lowest(l, 26)) / 2
    f['span_a'] = shift((f['tenkan'] + f['kijun']) / 2, 26)
    f['span_b'] = shift((highest(h, 52) + lowest(l, 52)) / 2, 26)
    # Parabolic SAR (0.02, 0.2)
    sar = np.full(n, NAN); trend = np.zeros(n)
    if n > 2:
        bull, af, ep, s = c[1] >= c[0], 0.02, h[0], l[0]
        if not bull:
            ep, s = l[0], h[0]
        for i in range(1, n):
            s = s + af * (ep - s)
            if bull:
                s = min(s, l[i - 1], l[i - 2] if i > 1 else l[i - 1])
                if l[i] < s:
                    bull, s, ep, af = False, ep, l[i], 0.02
                elif h[i] > ep:
                    ep, af = h[i], min(0.2, af + 0.02)
            else:
                s = max(s, h[i - 1], h[i - 2] if i > 1 else h[i - 1])
                if h[i] > s:
                    bull, s, ep, af = True, ep, h[i], 0.02
                elif l[i] < ep:
                    ep, af = l[i], min(0.2, af + 0.02)
            sar[i], trend[i] = s, 1 if bull else -1
    f['psar'], f['psar_dir'] = sar, trend
    # Supertrend (10, 3)
    atr10 = rma(tr, 10)
    ub, lb = hl2 + 3 * atr10, hl2 - 3 * atr10
    st_dir = np.zeros(n); fu = np.copy(ub); fl = np.copy(lb)
    for i in range(1, n):
        if math.isnan(atr10[i]):
            continue
        fu[i] = ub[i] if (math.isnan(fu[i - 1]) or ub[i] < fu[i - 1] or c[i - 1] > fu[i - 1]) else fu[i - 1]
        fl[i] = lb[i] if (math.isnan(fl[i - 1]) or lb[i] > fl[i - 1] or c[i - 1] < fl[i - 1]) else fl[i - 1]
        prev = st_dir[i - 1] or 1
        st_dir[i] = 1 if (prev == -1 and c[i] > fu[i]) else -1 if (prev == 1 and c[i] < fl[i]) else prev
    f['st_dir'], f['st_line'] = st_dir, np.where(st_dir > 0, fl, fu)
    # Heikin Ashi
    ha_c = (o + h + l + c) / 4
    ha_o = np.zeros(n); ha_o[0] = (o[0] + c[0]) / 2
    for i in range(1, n):
        ha_o[i] = (ha_o[i - 1] + ha_c[i - 1]) / 2
    f['ha_dir'] = np.sign(ha_c - ha_o)
    # Elder ray, linear regression, z-score
    f['bull_pow'], f['bear_pow'] = h - ema(c, 13), l - ema(c, 13)
    f['lr_slope'] = slope(c, 20)
    f['zscore'] = np.where(sd20 > 0, (c - mid) / sd20, 0)
    # volume family (only meaningful with real / tick volume)
    f['obv'] = np.cumsum(np.sign(np.nan_to_num(d)) * v)
    mfm = np.where(h - l > 0, ((c - l) - (h - c)) / (h - l), 0)
    f['cmf'] = rolling(mfm * v, 20, np.sum) / np.where(rolling(v, 20, np.sum) > 0, rolling(v, 20, np.sum), 1)
    f['adl'] = np.cumsum(mfm * v)
    rmf = hlc3 * v
    pos = rolling(np.where(hlc3 > shift(hlc3), rmf, 0), 14, np.sum); neg = rolling(np.where(hlc3 < shift(hlc3), rmf, 0), 14, np.sum)
    f['mfi'] = np.where(neg > 0, 100 - 100 / (1 + pos / np.where(neg > 0, neg, 1)), 100)
    f['force'] = ema(np.nan_to_num(d) * v, 13)
    f['vol_ratio'] = np.where(sma(v, 20) > 0, v / sma(v, 20), 1)
    f['vwap'] = rolling(hlc3 * v, 20, np.sum) / np.where(rolling(v, 20, np.sum) > 0, rolling(v, 20, np.sum), 1)
    # candles
    body = c - o
    rng = np.where(h - l > 0, h - l, NAN)
    f['body'], f['rng'] = body, rng
    f['body_pct'] = np.abs(body) / rng
    f['upper_w'] = (h - np.maximum(o, c)) / rng
    f['lower_w'] = (np.minimum(o, c) - l) / rng
    f['clv'] = ((c - l) - (h - c)) / rng                    # close location value: +1 at the high, -1 at the low
    # structure
    f['hh20'], f['ll20'] = shift(highest(h, 20)), shift(lowest(l, 20))
    f['hh100'], f['ll100'] = highest(h, 100), lowest(l, 100)
    return f


# ═══════════════════════════════════════════════════════════════
# RULES: one vote per indicator per candle
# ═══════════════════════════════════════════════════════════════
# key: (name, group, needs volume?)
RULES = {
    # trend / moving averages
    'px_ema20':   ('Price vs EMA 20', 'Trend', False),
    'px_sma50':   ('Price vs SMA 50', 'Trend', False),
    'px_sma200':  ('Price vs SMA 200', 'Trend', False),
    'ema9_21':    ('EMA 9 / 21 cross', 'Trend', False),
    'ema20_50':   ('EMA 20 / 50 trend', 'Trend', False),
    'golden':     ('Golden / death cross (50 / 200)', 'Trend', False),
    'ma_ribbon':  ('MA ribbon (9/21/50/100/200 order)', 'Trend', False),
    'hma':        ('Hull MA slope', 'Trend', False),
    'kama':       ('KAMA (adaptive MA)', 'Trend', False),
    'tema':       ('TEMA slope', 'Trend', False),
    'supertrend': ('Supertrend (10, 3)', 'Trend', False),
    'psar':       ('Parabolic SAR', 'Trend', False),
    'adx_di':     ('ADX / DI', 'Trend', False),
    'aroon':      ('Aroon (25)', 'Trend', False),
    'vortex':     ('Vortex (14)', 'Trend', False),
    'ichimoku':   ('Ichimoku cloud', 'Trend', False),
    'tk_cross':   ('Ichimoku Tenkan / Kijun', 'Trend', False),
    'lr_slope':   ('Linear regression slope', 'Trend', False),
    'heikin':     ('Heikin Ashi trend', 'Trend', False),
    'macd':       ('MACD line / signal', 'Trend', False),
    'macd_hist':  ('MACD histogram turn', 'Momentum', False),
    'ppo':        ('PPO', 'Momentum', False),
    'trix':       ('TRIX', 'Momentum', False),
    'kst':        ('KST (Know Sure Thing)', 'Momentum', False),
    'coppock':    ('Coppock curve', 'Momentum', False),
    'elder':      ('Elder Ray (bull / bear power)', 'Momentum', False),
    # oscillators
    'rsi_zone':   ('RSI 30 / 70 reversal', 'Oscillator', False),
    'rsi_50':     ('RSI above / below 50', 'Momentum', False),
    'stoch':      ('Stochastic %K / %D', 'Oscillator', False),
    'stochrsi':   ('Stochastic RSI', 'Oscillator', False),
    'cci':        ('CCI (20)', 'Oscillator', False),
    'willr':      ('Williams %R', 'Oscillator', False),
    'roc':        ('Rate of change (12)', 'Momentum', False),
    'mom':        ('Momentum (10)', 'Momentum', False),
    'uo':         ('Ultimate oscillator', 'Oscillator', False),
    'ao':         ('Awesome oscillator', 'Momentum', False),
    'ac':         ('Accelerator oscillator', 'Momentum', False),
    'fisher':     ('Fisher transform', 'Oscillator', False),
    'crsi':       ('Connors RSI', 'Oscillator', False),
    'cmo':        ('Chande momentum', 'Momentum', False),
    'tsi':        ('True strength index', 'Momentum', False),
    'dpo':        ('Detrended price oscillator', 'Oscillator', False),
    'zscore':     ('Z-score mean reversion', 'Oscillator', False),
    # volatility
    'bb_revert':  ('Bollinger band reversal', 'Volatility', False),
    'bb_break':   ('Bollinger breakout', 'Volatility', False),
    'kc_break':   ('Keltner channel breakout', 'Volatility', False),
    'donchian':   ('Donchian 20 breakout (turtle)', 'Volatility', False),
    'squeeze':    ('TTM squeeze release', 'Volatility', False),
    'mass':       ('Mass index reversal', 'Volatility', False),
    # volume
    'obv':        ('On-balance volume', 'Volume', True),
    'cmf':        ('Chaikin money flow', 'Volume', True),
    'mfi':        ('Money flow index', 'Volume', True),
    'adl':        ('Accumulation / distribution', 'Volume', True),
    'force':      ('Force index', 'Volume', True),
    'vwap':       ('Price vs VWAP', 'Volume', True),
    'vol_spike':  ('Volume spike candle', 'Volume', True),
    # candles
    'engulf':     ('Engulfing candle', 'Candles', False),
    'pin':        ('Pin bar / hammer / shooting star', 'Candles', False),
    'marubozu':   ('Marubozu (full-body candle)', 'Candles', False),
    'three':      ('Three soldiers / crows', 'Candles', False),
    'star':       ('Morning / evening star', 'Candles', False),
    'inside_brk': ('Inside bar breakout', 'Candles', False),
    'clv':        ('Close location (close near high / low)', 'Candles', False),
    # structure
    'hh_ll':      ('Higher highs / lower lows', 'Structure', False),
    'range_pos':  ('Position in the 100-bar range', 'Structure', False),
    'pivot':      ('Daily pivot point', 'Structure', False),
}
# how big players enter (liquidity sweeps, order blocks, fair value gaps, sessions …): store/institutional.py
from .institutional import RULES as _INST_RULES, votes as _inst_votes, text as _inst_text  # noqa: E402
RULES.update({k: (name, group, False) for k, (name, group) in _INST_RULES.items()})


def votes(f):
    """{rule: array of votes}; NaN → 0. Uses only data up to each candle (no look-ahead)."""
    with np.errstate(divide='ignore', invalid='ignore'):
        return _votes(f)


def _votes(f):
    c, o, h, l, n = f.c, f.o, f.h, f.l, f.n
    V = {}
    a = lambda x: np.nan_to_num(np.asarray(x, dtype=float))
    V['px_ema20'] = sgn(c - f.ema20)
    V['px_sma50'] = sgn(c - f.sma50)
    V['px_sma200'] = sgn(c - f.sma200)
    V['ema9_21'] = np.where(cross_up(f.ema9, f.ema21), 1, np.where(cross_dn(f.ema9, f.ema21), -1, 0.5 * sgn(f.ema9 - f.ema21)))
    V['ema20_50'] = sgn(f.ema20 - f.ema50) * np.where(sgn(f.ema20 - shift(f.ema20, 3)) == sgn(f.ema20 - f.ema50), 1, 0.4)
    V['golden'] = np.where(cross_up(f.sma50, f.sma200), 1, np.where(cross_dn(f.sma50, f.sma200), -1, 0.5 * sgn(f.sma50 - f.sma200)))
    st = a(np.sign(f.ema9 - f.ema21) + np.sign(f.ema21 - f.ema50) + np.sign(f.ema50 - f.ema100) + np.sign(f.ema100 - f.ema200))
    V['ma_ribbon'] = st / 4
    V['hma'] = sgn(f.hma - shift(f.hma))
    V['kama'] = sgn(c - f.kama) * np.where(sgn(f.kama - shift(f.kama, 3)) == sgn(c - f.kama), 1, 0.4)
    V['tema'] = sgn(f.tema - shift(f.tema))
    V['supertrend'] = np.where(f.st_dir != shift(f.st_dir), f.st_dir, 0.6 * f.st_dir)
    V['psar'] = np.where(f.psar_dir != shift(f.psar_dir), f.psar_dir, 0.5 * f.psar_dir)
    V['adx_di'] = sgn(f.pdi - f.mdi) * np.clip(a(f.adx) / 30, 0, 1) * (a(f.adx) >= 18)
    V['aroon'] = np.where((f.aroon_up > 70) & (f.aroon_dn < 30), 1, np.where((f.aroon_dn > 70) & (f.aroon_up < 30), -1, 0))
    V['vortex'] = sgn(f.vi_p - f.vi_m)
    cloud_top, cloud_bot = np.fmax(f.span_a, f.span_b), np.fmin(f.span_a, f.span_b)
    V['ichimoku'] = np.where(c > cloud_top, 1, np.where(c < cloud_bot, -1, 0))
    V['tk_cross'] = np.where(cross_up(f.tenkan, f.kijun), 1, np.where(cross_dn(f.tenkan, f.kijun), -1, 0.4 * sgn(f.tenkan - f.kijun)))
    V['lr_slope'] = np.clip(a(f.lr_slope / np.where(f.atr > 0, f.atr, 1)) * 5, -1, 1)
    V['heikin'] = f.ha_dir * np.where(f.ha_dir == shift(f.ha_dir), 1, 0.5)
    V['macd'] = np.where(cross_up(f.macd, f.macd_sig), 1, np.where(cross_dn(f.macd, f.macd_sig), -1, 0.5 * sgn(f.macd - f.macd_sig)))
    hd = f.macd_hist - shift(f.macd_hist)
    V['macd_hist'] = np.where((hd > 0) & (shift(hd) <= 0), 1, np.where((hd < 0) & (shift(hd) >= 0), -1, 0.3 * sgn(hd)))
    V['ppo'] = 0.6 * sgn(f.ppo) * np.where(sgn(f.ppo - shift(f.ppo)) == sgn(f.ppo), 1, 0.4)
    V['trix'] = sgn(f.trix) * np.where(sgn(f.trix - shift(f.trix)) == sgn(f.trix), 0.8, 0.3)
    V['kst'] = np.where(cross_up(f.kst, f.kst_sig), 1, np.where(cross_dn(f.kst, f.kst_sig), -1, 0.4 * sgn(f.kst - f.kst_sig)))
    V['coppock'] = np.where((f.coppock < 0) & (f.coppock > shift(f.coppock)), 0.7, np.where((f.coppock > 0) & (f.coppock < shift(f.coppock)), -0.7, 0))
    V['elder'] = np.where((f.ema21 > shift(f.ema21)) & (f.bear_pow < 0) & (f.bear_pow > shift(f.bear_pow)), 1,
                          np.where((f.ema21 < shift(f.ema21)) & (f.bull_pow > 0) & (f.bull_pow < shift(f.bull_pow)), -1, 0))
    r = f.rsi
    V['rsi_zone'] = np.where((shift(r) < 30) & (r >= 30), 1, np.where((shift(r) > 70) & (r <= 70), -1, np.where(r < 25, 0.4, np.where(r > 75, -0.4, 0))))
    V['rsi_50'] = np.clip(a(r - 50) / 20, -1, 1)
    k, dd = f.stoch_k, f.stoch_d
    V['stoch'] = np.where(cross_up(k, dd) & (k < 25), 1, np.where(cross_dn(k, dd) & (k > 75), -1, 0))
    sr = f.stochrsi
    V['stochrsi'] = np.where((shift(sr) < 20) & (sr >= 20), 1, np.where((shift(sr) > 80) & (sr <= 80), -1, 0))
    V['cci'] = np.where((shift(f.cci) < -100) & (f.cci >= -100), 1, np.where((shift(f.cci) > 100) & (f.cci <= 100), -1, np.clip(a(f.cci) / 300, -0.4, 0.4)))
    V['willr'] = np.where((shift(f.willr) < -80) & (f.willr >= -80), 1, np.where((shift(f.willr) > -20) & (f.willr <= -20), -1, 0))
    V['roc'] = np.clip(a(f.roc12) / np.where(a(f.atr / c * 100) > 0, a(f.atr / c * 100) * 3, 1), -1, 1)
    V['mom'] = np.clip(a(f.mom10 / np.where(f.atr > 0, f.atr * 3, 1)), -1, 1)
    V['uo'] = np.where(f.uo < 30, 0.7, np.where(f.uo > 70, -0.7, 0))
    V['ao'] = np.where(cross_up(f.ao, np.zeros(n)), 1, np.where(cross_dn(f.ao, np.zeros(n)), -1, 0.4 * sgn(f.ao - shift(f.ao))))
    V['ac'] = 0.5 * sgn(f.ac - shift(f.ac)) * (sgn(f.ac) == sgn(f.ac - shift(f.ac)))
    V['fisher'] = np.where(cross_up(f.fisher, f.fisher_sig) & (f.fisher < -1), 1, np.where(cross_dn(f.fisher, f.fisher_sig) & (f.fisher > 1), -1, 0))
    V['crsi'] = np.where(f.crsi < 15, 1, np.where(f.crsi > 85, -1, 0))
    V['cmo'] = np.clip(a(f.cmo) / 50, -1, 1)
    V['tsi'] = np.where(cross_up(f.tsi, f.tsi_sig), 1, np.where(cross_dn(f.tsi, f.tsi_sig), -1, 0.3 * sgn(f.tsi - f.tsi_sig)))
    V['dpo'] = np.clip(a(-f.dpo / np.where(f.atr > 0, f.atr * 3, 1)), -0.6, 0.6)
    V['zscore'] = np.where(f.zscore < -2, 1, np.where(f.zscore > 2, -1, 0))
    V['bb_revert'] = np.where((shift(c) < shift(f.bb_lo)) & (c > f.bb_lo), 1, np.where((shift(c) > shift(f.bb_up)) & (c < f.bb_up), -1, 0))
    V['bb_break'] = np.where((c > f.bb_up) & (shift(c) <= shift(f.bb_up)), 1, np.where((c < f.bb_lo) & (shift(c) >= shift(f.bb_lo)), -1, 0))
    V['kc_break'] = np.where((c > f.kc_up) & (shift(c) <= shift(f.kc_up)), 1, np.where((c < f.kc_lo) & (shift(c) >= shift(f.kc_lo)), -1, 0))
    V['donchian'] = np.where(c > f.dc_up, 1, np.where(c < f.dc_lo, -1, 0))
    rel = shift(f.squeeze.astype(float)) - f.squeeze.astype(float)
    V['squeeze'] = np.where(rel > 0, sgn(f.sqz_mom), 0)
    V['mass'] = np.where((shift(f.mass) > 27) & (f.mass < 26.5), -sgn(f.ema9 - shift(f.ema9, 5)), 0)
    if f.has_vol:
        V['obv'] = sgn(slope(f.obv, 10))
        V['cmf'] = np.clip(a(f.cmf) * 5, -1, 1)
        V['mfi'] = np.where(f.mfi < 20, 0.8, np.where(f.mfi > 80, -0.8, 0))
        V['adl'] = sgn(slope(f.adl, 10)) * 0.6
        V['force'] = sgn(f.force) * 0.6
        V['vwap'] = sgn(c - f.vwap) * 0.6
        V['vol_spike'] = np.where(f.vol_ratio > 2, sgn(c - o), 0)
    else:
        for key in ('obv', 'cmf', 'mfi', 'adl', 'force', 'vwap', 'vol_spike'):
            V[key] = np.zeros(n)
    pb, po = shift(c) - shift(o), shift(o)
    V['engulf'] = np.where((pb < 0) & (c > o) & (c >= shift(o)) & (o <= shift(c)), 1,
                           np.where((pb > 0) & (c < o) & (c <= shift(o)) & (o >= shift(c)), -1, 0))
    V['pin'] = np.where((f.lower_w > 0.6) & (f.body_pct < 0.3) & (l <= f.ll20), 1,
                        np.where((f.upper_w > 0.6) & (f.body_pct < 0.3) & (h >= f.hh20), -1, 0))
    V['marubozu'] = np.where(f.body_pct > 0.9, sgn(c - o) * 0.7, 0)
    b1, b2, b3 = sgn(c - o), sgn(shift(c) - shift(o)), sgn(shift(c, 2) - shift(o, 2))
    V['three'] = np.where((b1 > 0) & (b2 > 0) & (b3 > 0) & (c > shift(c)) & (shift(c) > shift(c, 2)), 0.8,
                          np.where((b1 < 0) & (b2 < 0) & (b3 < 0) & (c < shift(c)) & (shift(c) < shift(c, 2)), -0.8, 0))
    small_mid = shift(f.body_pct) < 0.3
    V['star'] = np.where((b3 < 0) & small_mid & (b1 > 0) & (c > (shift(o, 2) + shift(c, 2)) / 2), 1,
                         np.where((b3 > 0) & small_mid & (b1 < 0) & (c < (shift(o, 2) + shift(c, 2)) / 2), -1, 0))
    inside_prev = (shift(h) < shift(h, 2)) & (shift(l) > shift(l, 2))
    V['inside_brk'] = np.where(inside_prev & (c > shift(h)), 1, np.where(inside_prev & (c < shift(l)), -1, 0))
    V['clv'] = np.where(f.body_pct > 0.5, a(f.clv) * 0.6, 0)
    V['hh_ll'] = np.where((h > f.hh20) & (l > shift(l, 5)), 0.7, np.where((l < f.ll20) & (h < shift(h, 5)), -0.7, 0))
    pos = (c - f.ll100) / np.where(f.hh100 - f.ll100 > 0, f.hh100 - f.ll100, 1)
    V['range_pos'] = np.where(pos > 0.85, 0.5, np.where(pos < 0.15, -0.5, 0))
    V['pivot'] = _pivot_votes(f)
    V.update(_inst_votes(f))
    out = {}
    for key in RULES:
        arr = np.nan_to_num(np.asarray(V.get(key, np.zeros(n)), dtype=float))
        arr[:60] = 0                                     # warm-up: indicators not settled yet
        out[key] = np.clip(arr, -1, 1)
    return out


def _pivot_votes(f):
    """Classic daily pivot from the previous UTC day: above P = bullish bias, below = bearish."""
    n = f.n
    if f.t is None or n < 2:
        return np.zeros(n)
    day = f.t // 86400
    out = np.zeros(n)
    cur, dh, dl, dc = None, None, None, None
    p = None
    for i in range(n):
        if day[i] != cur:
            if cur is not None and dh is not None:
                p = (dh + dl + dc) / 3
            cur, dh, dl = day[i], f.h[i], f.l[i]
        dh, dl, dc = max(dh, f.h[i]), min(dl, f.l[i]), f.c[i]
        if p is not None:
            out[i] = 0.5 if f.c[i] > p else -0.5
    return out


def explain(f, V, i):
    """What each indicator says on candle i, in words."""
    rows = []
    fmt = lambda x, d=2: '—' if x is None or (isinstance(x, float) and math.isnan(x)) else f'{x:.{d}f}'
    for key, (name, group, needs_vol) in RULES.items():
        v = float(V[key][i])
        if needs_vol and not f.has_vol:
            txt, v = 'no volume on this market', 0.0
        else:
            word = 'buy' if v > 0.15 else 'sell' if v < -0.15 else 'neutral'
            detail = {
                'rsi_zone': f"RSI {fmt(f.rsi[i], 0)}", 'rsi_50': f"RSI {fmt(f.rsi[i], 0)}",
                'stoch': f"%K {fmt(f.stoch_k[i], 0)} / %D {fmt(f.stoch_d[i], 0)}", 'stochrsi': f"StochRSI {fmt(f.stochrsi[i], 0)}",
                'cci': f"CCI {fmt(f.cci[i], 0)}", 'willr': f"%R {fmt(f.willr[i], 0)}", 'adx_di': f"ADX {fmt(f.adx[i], 0)}, +DI {fmt(f.pdi[i], 0)} / -DI {fmt(f.mdi[i], 0)}",
                'mfi': f"MFI {fmt(f.mfi[i], 0)}", 'uo': f"UO {fmt(f.uo[i], 0)}", 'crsi': f"CRSI {fmt(f.crsi[i], 0)}",
                'zscore': f"z {fmt(f.zscore[i])}", 'supertrend': 'up' if f.st_dir[i] > 0 else 'down', 'psar': 'below price' if f.psar_dir[i] > 0 else 'above price',
                'ichimoku': 'above the cloud' if v > 0 else 'below the cloud' if v < 0 else 'inside the cloud',
                'squeeze': 'squeeze released' if v else ('in a squeeze' if f.squeeze[i] else 'no squeeze'),
                'bb_revert': f"%B {fmt(f.bb_pct[i])}", 'bb_break': f"%B {fmt(f.bb_pct[i])}",
            }.get(key, '') or _inst_text(key, v)
            txt = word + (f' · {detail}' if detail else '')
        rows.append({'key': key, 'name': name, 'group': group, 'vote': round(v, 2), 'text': txt})
    return rows


def from_candles(candles):
    """compute() from a list of {'time','open','high','low','close','volume'} dicts."""
    g = lambda k: [float(x.get(k) or 0) for x in candles]
    return compute(g('open'), g('high'), g('low'), g('close'), g('volume'), [int(x['time']) for x in candles])
