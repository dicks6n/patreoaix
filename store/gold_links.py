# store/gold_links.py
"""
Markets that move with gold, measured from price history, for the AI Gold Basket.

When gold gives the scalper a trade, the markets that have historically moved with gold (or against it) are
traded too, each in the direction its history says:

  correlation > 0   moves WITH gold     gold BUY  → BUY  that market   (silver, platinum, AUD, NZD, EUR)
  correlation < 0   moves AGAINST gold  gold BUY  → SELL that market   (USD/CHF, USD/JPY, USD/CAD)

How the pairs are chosen
  • Daily closes for the last ~2 years (chart_scanner.candles_for, 1d) are lined up by date with gold and the
    correlation of daily % moves is measured. The last 90 days are measured on their own too: a market only
    counts when both windows agree on the sign and the long window is at least MIN_CORR strong.
  • When a market's history can't be downloaded, the long-run figure in LONG_RUN is used (daily returns,
    2015 – 2025, rounded) and the row is marked as such.
  • The strongest MAX_LINKS markets are used. Results are cached for 12 hours.

How a linked trade is built (follow())
  • Stop: gold's stop measured in gold ATRs (14 bars on the same chart) × that market's own ATR, so each trade
    gets a stop that fits how much that market normally moves. Target: SCALP_RR × the stop.
  • The market's own AI scanner must not point the other way (a link alone is not enough when its chart disagrees).
  • Size: LINK_RISK_SHARE of the trader's risk per trade, inside the same total-risk cap as gold, one position
    per market, no hedging against an open position on that market.
"""
import logging
import math
from decimal import Decimal

from django.core.cache import cache

logger = logging.getLogger(__name__)

GOLD = 'XAUUSD'
CANDIDATES = ('XAGUSD', 'XPTUSD', 'AUDUSD', 'NZDUSD', 'EURUSD', 'GBPUSD', 'USDCHF', 'USDJPY', 'USDCAD')
LONG_RUN = {                      # correlation of daily returns with gold, 2015 – 2025 (approximate, used as a fallback)
    'XAGUSD': 0.78, 'XPTUSD': 0.55, 'AUDUSD': 0.35, 'NZDUSD': 0.31, 'EURUSD': 0.30,
    'GBPUSD': 0.20, 'USDCHF': -0.36, 'USDJPY': -0.30, 'USDCAD': -0.22,
}
NAMES = {'XAGUSD': 'Silver', 'XPTUSD': 'Platinum', 'AUDUSD': 'AUD/USD', 'NZDUSD': 'NZD/USD', 'EURUSD': 'EUR/USD',
         'GBPUSD': 'GBP/USD', 'USDCHF': 'USD/CHF', 'USDJPY': 'USD/JPY', 'USDCAD': 'USD/CAD'}
MIN_CORR = 0.30
MAX_LINKS = 3
MIN_DAYS, RECENT_DAYS = 120, 90
LINK_RISK_SHARE = Decimal('0.5')
SOURCE = 'AI_GOLD_LINK'
CACHE_KEY, CACHE_TTL = 'goldlinks:v1', 12 * 3600


def _daily(symbol):
    from . import chart_scanner
    try:
        rows = chart_scanner.candles_for(symbol, '1d')['candles'] or []
    except Exception as e:
        logger.info(f'gold links: no daily history for {symbol}: {e}')
        return {}
    return {int(c['time']) // 86400: float(c['close']) for c in rows if c.get('time') and c.get('close')}


def _returns(closes, days):
    out = {}
    for d in days:
        p, c = closes.get(d - 1), closes.get(d)
        if p and c and p > 0 and c > 0:
            out[d] = math.log(c / p)
    return out


def corr(a, b):
    n = len(a)
    if n < 3:
        return None
    ma, mb = sum(a) / n, sum(b) / n
    va = sum((x - ma) ** 2 for x in a)
    vb = sum((y - mb) ** 2 for y in b)
    if va <= 0 or vb <= 0:
        return None
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / math.sqrt(va * vb)


def measure(gold_closes, other_closes):
    """(long-window correlation, last-90-days correlation, days used) from two {day: close} maps."""
    days = sorted(set(gold_closes) & set(other_closes))
    g, o = _returns(gold_closes, days), _returns(other_closes, days)
    both = [d for d in days if d in g and d in o]
    if len(both) < MIN_DAYS:
        return None, None, len(both)
    full = corr([g[d] for d in both], [o[d] for d in both])
    recent = both[-RECENT_DAYS:]
    rec = corr([g[d] for d in recent], [o[d] for d in recent])
    return full, rec, len(both)


def table(refresh=False):
    """Every candidate with its correlation to gold, strongest first. Each row:
    {symbol, name, corr, recent, days, measured, use, follows}."""
    if not refresh:
        hit = cache.get(CACHE_KEY)
        if hit is not None:
            return hit
    gold = _daily(GOLD)
    rows = []
    for sym in CANDIDATES:
        full = rec = None
        days = 0
        if gold:
            full, rec, days = measure(gold, _daily(sym))
        measured = full is not None
        c = full if measured else LONG_RUN[sym]
        stable = (rec is None) or (rec * c > 0)
        rows.append({'symbol': sym, 'name': NAMES[sym], 'corr': round(c, 2), 'recent': round(rec, 2) if rec is not None else None,
                     'days': days, 'measured': measured, 'stable': stable,
                     'follows': 'with gold' if c > 0 else 'against gold'})
    rows.sort(key=lambda r: -abs(r['corr']))
    n = 0
    for r in rows:
        r['use'] = bool(abs(r['corr']) >= MIN_CORR and r['stable'] and n < MAX_LINKS)
        n += r['use']
    cache.set(CACHE_KEY, rows, CACHE_TTL if any(r['measured'] for r in rows) else 3600)
    return rows


def linked():
    return [r for r in table() if r['use']]


def side_for(row, gold_direction):
    if row['corr'] > 0:
        return gold_direction
    return 'SELL' if gold_direction == 'BUY' else 'BUY'


def atr(candles, n=14):
    rows = [c for c in (candles or [])[:-1] if c.get('high') is not None]       # last candle is still forming
    if len(rows) < n + 1:
        return None
    trs = []
    for i in range(len(rows) - n, len(rows)):
        h, lo, pc = float(rows[i]['high']), float(rows[i]['low']), float(rows[i - 1]['close'])
        trs.append(max(h - lo, abs(h - pc), abs(lo - pc)))
    return sum(trs) / n


def stop_in_atrs(gold_risk_px, tf):
    """Gold's stop distance in ATRs on this chart, kept between 0.5 and 3."""
    from . import chart_scanner
    a = atr(chart_scanner.candles_for(GOLD, tf)['candles'])
    if not a:
        return 1.5
    return max(0.5, min(3.0, float(gold_risk_px) / a))
