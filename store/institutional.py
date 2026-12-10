# store/institutional.py
"""
How big players (banks, funds, central-bank desks) enter, turned into rules the research engine can test.

Large orders cannot be filled at one price. Desks need the other side: resting stop orders above old highs and below
old lows ("liquidity"). So they push price into those stops, fill against them, and the real move starts after the
sweep. They also leave footprints: fast one-way candles (displacement), gaps the market did not trade through (fair
value gaps), the last opposite candle before the move (order block), and they work in their own hours (London and
New York opens), around round numbers, at month end, and with the higher-timeframe trend.

Every idea below is one rule with a vote per candle (+1 buy, -1 sell, 0 nothing), computed only from candles up to
that one (no look-ahead). research.build() scores each rule on the whole stored history (gold: 2009 → today) with a
train / test split and per-year results; a rule that did not make money after costs gets weight 0 and stops voting.
Nothing here is assumed to work: the history decides.

    sweep_pd      Stop hunt of yesterday's high / low (closed back inside)
    sweep_asia    London / New York sweep of the Asian range (the "Judas swing")
    sweep_swing   Stop hunt of the 20-candle high / low, long wick back inside
    fvg           Retest of a fresh fair value gap left by a displacement candle
    order_block   Retest of the order block (last opposite candle) before a break of structure
    bos           Break of structure with displacement (desks pushing through a level)
    discount      Buy in discount / sell in premium of the 20-day range, with the daily trend
    daily_open    Below the day's open in an up-trend / above it in a down-trend (accumulation → distribution)
    round_num     Rejection of a big round number (gold: every $50)
    shock_follow  The candle after a news-sized shock candle (≥ 3 ATR): follow it
    shock_fade    … or fade it (the engine keeps whichever history supports, often neither)
    month_end     Month-end rebalancing: last 2 days, against the month's move, London fix hours
    htf_trend     Daily trend (previous daily close vs its 50-day average)
"""
import numpy as np

RULES = {
    'sweep_pd':     ("Stop hunt of yesterday's high / low", 'Institutional'),
    'sweep_asia':   ('Asian range sweep at London / NY (Judas swing)', 'Institutional'),
    'sweep_swing':  ('Stop hunt of the 20-candle high / low', 'Institutional'),
    'fvg':          ('Fair value gap retest', 'Institutional'),
    'order_block':  ('Order block retest', 'Institutional'),
    'bos':          ('Break of structure with displacement', 'Institutional'),
    'discount':     ('Premium / discount of the 20-day range', 'Institutional'),
    'daily_open':   ("Price vs the day's open, with the daily trend", 'Institutional'),
    'round_num':    ('Round-number rejection', 'Institutional'),
    'shock_follow': ('After a news-sized shock candle: follow', 'News'),
    'shock_fade':   ('After a news-sized shock candle: fade', 'News'),
    'month_end':    ('Month-end rebalancing (funds)', 'Institutional'),
    'htf_trend':    ('Daily trend (50-day)', 'Institutional'),
}

DAY = 86400


def _ffill_by_day(day, values):
    """Map one value per day (aligned with np.unique(day)) to every candle."""
    _, inv = np.unique(day, return_inverse=True)
    return values[inv]


def _daily(t, h, l, c, o):
    """Per UTC day: high, low, close, open + the index of each candle's day."""
    day = t // DAY
    days, start = np.unique(day, return_index=True)
    dh = np.maximum.reduceat(h, start)
    dl = np.minimum.reduceat(l, start)
    end = np.r_[start[1:], len(c)] - 1
    dc, do = c[end], o[start]
    _, inv = np.unique(day, return_inverse=True)
    return days, dh, dl, dc, do, inv, start


def _cum_by_group(vals, inv, start, fn):
    """Running max/min inside each day (vectorised accumulate per day)."""
    out = np.empty_like(vals)
    bounds = np.r_[start, len(vals)]
    for a, b in zip(bounds[:-1], bounds[1:]):
        out[a:b] = fn.accumulate(vals[a:b])
    return out


def votes(f):
    with np.errstate(divide='ignore', invalid='ignore'):
        return _votes(f)


def _votes(f):
    n = f.n
    o, h, l, c = f.o, f.h, f.l, f.c
    atr = np.where(np.isfinite(f.atr) & (f.atr > 0), f.atr, np.nan)
    V = {k: np.zeros(n) for k in RULES}
    if n < 80:
        return V
    rng = h - l
    body = c - o
    body_pct = np.nan_to_num(np.abs(body) / np.where(rng > 0, rng, np.nan))
    up_w = np.nan_to_num((h - np.maximum(o, c)) / np.where(rng > 0, rng, np.nan))
    lo_w = np.nan_to_num((np.minimum(o, c) - l) / np.where(rng > 0, rng, np.nan))
    size = np.nan_to_num(rng / atr)
    disp = (size >= 1.8) & (body_pct >= 0.6)                 # displacement: fast, one-way candle

    have_t = f.t is not None and len(f.t) == n
    gran = int(np.median(np.diff(f.t[-200:]))) if have_t and n > 200 else DAY
    intraday = have_t and gran < DAY

    win = np.lib.stride_tricks.sliding_window_view
    # ── daily context (previous days only) ──
    if have_t:
        t = f.t
        days, dh, dl, dc, do, inv, start = _daily(t, h, l, c, o)
        nd = len(days)
        prev = lambda a: np.r_[np.nan, a[:-1]]                # value of the previous day
        pdh, pdl = prev(dh)[inv], prev(dl)[inv]
        dcl = prev(dc)
        sma50 = np.full(nd, np.nan)
        if nd >= 51:
            cs = np.cumsum(np.r_[0, dc])
            sma50[50:] = (cs[50:nd] - cs[:nd - 50]) / 50       # average of the 50 days BEFORE day k
        trend_d = np.sign(dcl - sma50)                          # previous close vs its 50-day average
        trend = np.nan_to_num(trend_d[inv])
        V['htf_trend'] = 0.5 * trend
        # 20-day dealing range (previous 20 days)
        hi20 = np.full(nd, np.nan); lo20 = np.full(nd, np.nan)
        if nd > 20:
            hi20[20:] = win(dh, 20).max(axis=1)[:-1]; lo20[20:] = win(dl, 20).min(axis=1)[:-1]
        rh, rl = hi20[inv], lo20[inv]
        pos = (c - rl) / np.where(rh - rl > 0, rh - rl, np.nan)
        V['discount'] = np.where((trend > 0) & (pos < 0.5) & (pos > 0), 0.7,
                                 np.where((trend < 0) & (pos > 0.5) & (pos < 1), -0.7, 0))
        hour = (t % DAY) // 3600
        if intraday:
            # yesterday's high / low swept and closed back inside
            V['sweep_pd'] = np.where((l < pdl) & (c > pdl) & (lo_w > 0.35), 1,
                                     np.where((h > pdh) & (c < pdh) & (up_w > 0.35), -1, 0))
            # Asian range (00–07 UTC) of the same day, swept in London / NY hours
            asia = hour < 7
            ah = np.where(asia, h, -np.inf); al = np.where(asia, l, np.inf)
            run_ah = _cum_by_group(ah, inv, start, np.maximum)
            run_al = _cum_by_group(al, inv, start, np.minimum)
            active = (hour >= 7) & (hour < 17) & np.isfinite(run_ah) & np.isfinite(run_al)
            V['sweep_asia'] = np.where(active & (l < run_al) & (c > run_al), 1,
                                       np.where(active & (h > run_ah) & (c < run_ah), -1, 0))
            # day open: buy below it in an up-trend, sell above it in a down-trend (London / NY only)
            dopen = do[inv]
            sess = (hour >= 7) & (hour < 17)
            V['daily_open'] = np.where(sess & (trend > 0) & (c < dopen), 0.6, np.where(sess & (trend < 0) & (c > dopen), -0.6, 0))
            # month end: last 2 business days of the month (known from the calendar), 14–16 UTC (London fix),
            # against the month-to-date move
            dday = (t // DAY).astype('datetime64[D]')
            months = dday.astype('datetime64[M]')
            _, m_start, m_inv = np.unique(months, return_index=True, return_inverse=True)
            mstart_c = o[m_start][m_inv]
            m_end = (months + 1).astype('datetime64[D]')                  # first day of next month
            is_last2 = np.busday_count(dday + 1, m_end) < 2                 # fewer than 2 business days left after today
            is_last2 &= np.is_busday(dday)
            fix = (hour >= 14) & (hour < 16)
            V['month_end'] = np.where(is_last2 & fix, -0.6 * np.sign(c - mstart_c), 0)

    # ── swing stop hunt (any timeframe) ──
    win = np.lib.stride_tricks.sliding_window_view
    hh20 = np.r_[np.full(20, np.nan), win(h, 20).max(axis=1)[:-1]]     # previous 20 candles, not this one
    ll20 = np.r_[np.full(20, np.nan), win(l, 20).min(axis=1)[:-1]]
    V['sweep_swing'] = np.where((l < ll20) & (c > ll20) & (lo_w > 0.5), 1, np.where((h > hh20) & (c < hh20) & (up_w > 0.5), -1, 0))
    # break of structure with displacement
    V['bos'] = np.where(disp & (c > hh20) & (body > 0), 1, np.where(disp & (c < ll20) & (body < 0), -1, 0))

    # ── fair value gaps and order blocks (state machines) ──
    fvg = np.zeros(n); ob = np.zeros(n)
    bull_fvg = bear_fvg = None          # (top, bottom, born)
    bull_ob = bear_ob = None
    last_bear = last_bull = None        # index of the last bearish / bullish candle
    for i in range(2, n):
        a = atr[i]
        if not (a > 0):
            continue
        # new gaps: candle i-1 is the displacement, i-2 and i do not overlap
        if disp[i - 1] and body[i - 1] > 0 and l[i] > h[i - 2]:
            bull_fvg = (l[i], h[i - 2], i)
        elif disp[i - 1] and body[i - 1] < 0 and h[i] < l[i - 2]:
            bear_fvg = (l[i - 2], h[i], i)
        # new order blocks: displacement that breaks the 20-candle high / low
        if disp[i] and body[i] > 0 and h[i] > (hh20[i] if np.isfinite(hh20[i]) else np.inf) and last_bear is not None and i - last_bear <= 3:
            bull_ob = (h[last_bear], l[last_bear], i)
        elif disp[i] and body[i] < 0 and l[i] < (ll20[i] if np.isfinite(ll20[i]) else -np.inf) and last_bull is not None and i - last_bull <= 3:
            bear_ob = (h[last_bull], l[last_bull], i)
        # retests (at least 3 candles after the zone formed, within 60)
        if bull_fvg and 3 <= i - bull_fvg[2] <= 60:
            top, bot, _ = bull_fvg
            if l[i] <= top and c[i] > bot and c[i] > o[i]:
                fvg[i] = 1; bull_fvg = None
            elif c[i] < bot:
                bull_fvg = None                                   # gap failed
        elif bull_fvg and i - bull_fvg[2] > 60:
            bull_fvg = None
        if bear_fvg and 3 <= i - bear_fvg[2] <= 60:
            top, bot, _ = bear_fvg
            if h[i] >= bot and c[i] < top and c[i] < o[i]:
                fvg[i] = -1; bear_fvg = None
            elif c[i] > top:
                bear_fvg = None
        elif bear_fvg and i - bear_fvg[2] > 60:
            bear_fvg = None
        if bull_ob and 3 <= i - bull_ob[2] <= 100:
            top, bot, _ = bull_ob
            if l[i] <= top and c[i] > bot and c[i] > o[i]:
                ob[i] = 1; bull_ob = None
            elif c[i] < bot:
                bull_ob = None
        elif bull_ob and i - bull_ob[2] > 100:
            bull_ob = None
        if bear_ob and 3 <= i - bear_ob[2] <= 100:
            top, bot, _ = bear_ob
            if h[i] >= bot and c[i] < top and c[i] < o[i]:
                ob[i] = -1; bear_ob = None
            elif c[i] > top:
                bear_ob = None
        elif bear_ob and i - bear_ob[2] > 100:
            bear_ob = None
        if body[i] < 0:
            last_bear = i
        elif body[i] > 0:
            last_bull = i
    V['fvg'], V['order_block'] = fvg, ob

    # ── round numbers (gold ≈ every $50; scaled for other prices) ──
    p = np.nanmedian(c[-500:])
    step = 50.0 if 500 <= p < 20000 else 10 ** (np.floor(np.log10(p)) - 1) * 5 if p > 0 else 0
    if step > 0:
        lvl_below = np.floor(c / step) * step
        lvl_above = lvl_below + step
        touched_dn = (l <= lvl_below) & (c > lvl_below) & (lo_w > 0.4)
        touched_up = (h >= lvl_above) & (c < lvl_above) & (up_w > 0.4)
        V['round_num'] = np.where(touched_dn, 0.8, np.where(touched_up, -0.8, 0))

    # ── news-sized shock candles: the candle after one ──
    shock = (np.r_[0, size[:-1]] >= 3.0) & (np.r_[0, body_pct[:-1]] >= 0.6)
    sdir = np.sign(np.r_[0, body[:-1]])
    V['shock_follow'] = np.where(shock, sdir, 0)
    V['shock_fade'] = np.where(shock, -sdir, 0)

    for k in V:
        V[k] = np.clip(np.nan_to_num(V[k].astype(float)), -1, 1)
    return V


TEXT = {
    'sweep_pd': ("swept yesterday's low and closed back above: sell stops taken", "swept yesterday's high and closed back below: buy stops taken"),
    'sweep_asia': ('took the Asian low and reclaimed it', 'took the Asian high and fell back'),
    'sweep_swing': ('stop hunt below the 20-candle low, long lower wick', 'stop hunt above the 20-candle high, long upper wick'),
    'fvg': ('bullish fair value gap retested and held', 'bearish fair value gap retested and held'),
    'order_block': ('bullish order block retested and held', 'bearish order block retested and held'),
    'bos': ('broke structure up with a displacement candle', 'broke structure down with a displacement candle'),
    'discount': ('in the discount half of the 20-day range, daily trend up', 'in the premium half of the 20-day range, daily trend down'),
    'daily_open': ("below the day's open in a daily up-trend", "above the day's open in a daily down-trend"),
    'round_num': ('rejected a round number from above', 'rejected a round number from below'),
    'shock_follow': ('after a bullish shock candle', 'after a bearish shock candle'),
    'shock_fade': ('fading a bearish shock candle', 'fading a bullish shock candle'),
    'month_end': ('month-end: funds buying back a down month', 'month-end: funds selling a strong month'),
    'htf_trend': ('daily trend up', 'daily trend down'),
}


def text(key, vote):
    pair = TEXT.get(key)
    if not pair or abs(vote) < 0.15:
        return ''
    return pair[0] if vote > 0 else pair[1]
