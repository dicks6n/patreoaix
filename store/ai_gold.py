# store/ai_gold.py
"""
AI Gold Auto-Trader on real XAUUSD prices.

  Entry   The chart scanner reads the real 15-minute gold chart (scalp style:
          5m / 15m / 1h). A trade is opened only when it gives a BUY or SELL
          setup, at the live ask (buy) or bid (sell), with the setup's stop
          loss and take profit. No setup → no trade.
  Size    1 % of the funded balance at risk at the stop, 0.01 – 1.00 lots.
  Exit    The trade stays open until the real market touches the stop loss or
          take profit (checked against 1-minute candles since entry, so touches
          between checks are not missed), or until MAX_HOLD has passed, when it
          closes at the market price.
  Payout  Wins are credited at the funded account's retention rate (88 %);
          losses are charged in full. The balance only changes when a trade closes.

settle_user() / settle_all() close trades that have hit a level; the price
tracker calls settle_all() so trades close even when nobody has the page open.
"""
import logging
from datetime import timedelta
from decimal import Decimal, ROUND_DOWN

from django.db import transaction
from django.utils import timezone

from . import mt5_service as mt5

logger = logging.getLogger(__name__)

SYMBOL = 'XAUUSD'
STYLE = 'scalp'                       # 15-minute chart, 1-hour trend filter
RISK_PER_TRADE = Decimal('0.01')      # of funded balance
MIN_LOTS, MAX_LOTS = Decimal('0.01'), Decimal('1.00')
MAX_HOLD = timedelta(hours=5)         # 20 bars of the 15-minute chart
RETENTION = Decimal('0.88')           # share of a winning trade's profit the trader keeps


def _models():
    from .models import ClientAIToggle, FundedAccount, FundedTrade, Transaction
    return ClientAIToggle, FundedAccount, FundedTrade, Transaction


def _d(v):
    return Decimal(str(v)).quantize(Decimal('0.01'))


def trade_dict(t, quote=None):
    out = {
        'trade_id': t.id,
        'direction': t.direction,
        'entry': float(t.entry_price),
        'exit': float(t.exit_price) if t.exit_price is not None else None,
        'sl': float(t.stop_loss) if t.stop_loss is not None else None,
        'tp': float(t.take_profit) if t.take_profit is not None else None,
        'lot_size': float(t.lot_size),
        'profit': float(t.profit_amount),
        'status': t.status,
        'reason': t.close_reason,
        'note': t.signal_note,
        'opened_at': t.created_at.isoformat() if t.created_at else None,
        'closed_at': t.closed_at.isoformat() if t.closed_at else None,
    }
    if t.status == 'OPEN' and quote is not None:
        close = quote.bid if t.direction == 'BUY' else quote.ask
        out['current'] = float(close)
        out['floating'] = round(float(mt5.calc_profit(SYMBOL, t.direction, t.lot_size, t.entry_price, close)), 2)
    return out


# ═══════════════════════════════════════════════════════════════
# SETTLEMENT
# ═══════════════════════════════════════════════════════════════
def _first_touch(t, candles, spread):
    """Walk 1-minute candles after entry; return (price, 'SL'|'TP') for the first level touched."""
    sl = float(t.stop_loss) if t.stop_loss is not None else None
    tp = float(t.take_profit) if t.take_profit is not None else None
    opened = int(t.created_at.timestamp())
    for c in candles:
        if c['time'] + 60 <= opened:          # candle finished before the trade existed
            continue
        lo, hi = float(c['low']), float(c['high'])
        if t.direction == 'BUY':              # a buy closes at the bid
            hit_sl = sl is not None and lo <= sl
            hit_tp = tp is not None and hi >= tp
        else:                                 # a sell closes at the ask
            hit_sl = sl is not None and hi + spread >= sl
            hit_tp = tp is not None and lo + spread <= tp
        if hit_sl:                            # both in one candle: assume the stop came first
            return sl, 'SL'
        if hit_tp:
            return tp, 'TP'
    return None, None


def _close(t, price, reason):
    ClientAIToggle, FundedAccount, FundedTrade, Transaction = _models()
    with transaction.atomic():
        t = FundedTrade.objects.select_for_update().get(pk=t.pk)
        if t.status != 'OPEN':
            return None
        acct = FundedAccount.objects.select_for_update().get(pk=t.funded_account_id)
        gross = mt5.calc_profit(SYMBOL, t.direction, t.lot_size, t.entry_price, price)
        net = gross * RETENTION if gross > 0 else gross
        t.exit_price = _d(price)
        t.profit_percent = RETENTION if gross > 0 else Decimal('1.00')
        t.profit_amount = _d(net)
        t.status = 'WON' if net > 0 else 'LOST'
        t.close_reason = reason
        t.closed_at = timezone.now()
        t.save(update_fields=['exit_price', 'profit_percent', 'profit_amount', 'status', 'close_reason', 'closed_at'])
        acct.balance = _d(acct.balance + t.profit_amount)
        acct.save(update_fields=['balance'])
        Transaction.objects.create(
            user=t.user, amount=t.profit_amount, transaction_type='AI_GOLD_TRADE',
            details=(f"AI Gold {t.direction} {t.lot_size} XAUUSD {t.entry_price} → {t.exit_price} "
                     f"({ {'SL': 'stop loss', 'TP': 'take profit', 'TIME': 'time exit'}.get(reason, reason) }). "
                     f"Result {t.profit_amount:+}. Balance ${acct.balance}"),
        )
    return t


def settle_trades(trades):
    """Close any of these OPEN trades whose stop / target was touched or whose time is up."""
    trades = list(trades)
    if not trades:
        return []
    from . import chart_scanner
    quote = mt5.cached_quote(SYMBOL)
    spec = mt5.SPECS[SYMBOL]
    spread = float(spec.spread * spec.point)
    candles = chart_scanner.candles_for(SYMBOL, '1m')['candles']
    closed = []
    for t in trades:
        price, reason = _first_touch(t, candles, spread)
        if price is None and quote is not None:
            # live quote may be newer than the last candle
            cur = float(quote.bid if t.direction == 'BUY' else quote.ask)
            sl, tp = t.stop_loss, t.take_profit
            if t.direction == 'BUY':
                if sl is not None and cur <= float(sl): price, reason = float(sl), 'SL'
                elif tp is not None and cur >= float(tp): price, reason = float(tp), 'TP'
            else:
                if sl is not None and cur >= float(sl): price, reason = float(sl), 'SL'
                elif tp is not None and cur <= float(tp): price, reason = float(tp), 'TP'
            if price is None and timezone.now() - t.created_at >= MAX_HOLD:
                price, reason = cur, 'TIME'
        if price is not None:
            done = _close(t, price, reason)
            if done:
                closed.append(done)
    return closed


def settle_user(user):
    _, _, FundedTrade, _ = _models()
    return settle_trades(FundedTrade.objects.filter(user=user, asset=SYMBOL, status='OPEN'))


def settle_all():
    _, _, FundedTrade, _ = _models()
    try:
        return settle_trades(FundedTrade.objects.filter(asset=SYMBOL, status='OPEN').select_related('funded_account'))
    except Exception as e:
        logger.warning(f"AI Gold settlement failed: {e}")
        return []


# ═══════════════════════════════════════════════════════════════
# ONE AUTO-TRADER CYCLE
# ═══════════════════════════════════════════════════════════════
def lots_for(balance, risk_per_lot):
    if risk_per_lot <= 0:
        return MIN_LOTS
    lots = (Decimal(str(balance)) * RISK_PER_TRADE / Decimal(str(risk_per_lot))).quantize(Decimal('0.01'), rounding=ROUND_DOWN)
    return max(MIN_LOTS, min(MAX_LOTS, lots))


def run_cycle(user, funded_account, ai_toggle):
    """
    Settle → (if nothing is open and the daily allowance allows) look for a setup and open one.
    Returns {'trades': closed trades, 'opened': new trade or None, 'open_trade': running trade or None,
             'message': what the AI did, 'live_price': float|None}
    """
    ClientAIToggle, FundedAccount, FundedTrade, _ = _models()
    closed = [trade_dict(t) for t in settle_user(user)]
    quote = mt5.cached_quote(SYMBOL)
    live = float(quote.bid) if quote else None
    open_t = FundedTrade.objects.filter(user=user, asset=SYMBOL, status='OPEN').order_by('-created_at').first()
    res = {'trades': closed, 'opened': None, 'open_trade': trade_dict(open_t, quote) if open_t else None,
           'message': '', 'live_price': live}
    if open_t:
        res['message'] = 'Managing the open trade until its stop loss or take profit is reached.'
        return res
    if not ai_toggle.can_trade_today():
        res['message'] = 'Daily trade limit reached.'
        return res
    funded_account.refresh_from_db()
    if funded_account.balance <= 0:
        res['message'] = 'Funded balance is $0.'
        return res

    try:
        mt5.require_market_open(SYMBOL)          # say "market closed" plainly instead of "no price"
    except mt5.TradeError as e:
        res['message'] = f"{e}. No trade opened."
        return res

    q = mt5.live_quote(SYMBOL)
    if q is None:
        res['message'] = 'No live gold price right now (market closed or feed offline). No trade opened.'
        return res

    news = news_blackout()
    if news:
        return {'message': news, 'opened': None}

    from . import chart_scanner
    a = chart_scanner.analyse(SYMBOL, STYLE)
    if not a.get('ok'):
        res['message'] = f"Chart analysis unavailable: {a.get('error') or 'no data'}. No trade opened."
        return res
    if a['signal'] == 'WAIT' or not a.get('plan'):
        lean = (a.get('lean') or '').lower()
        res['message'] = (f"No clear setup on the 15-minute chart (strength {a['confidence']}, leaning {lean}). "
                          f"Waiting.")
        return res

    direction = a['signal']
    entry = q.ask if direction == 'BUY' else q.bid
    sl, tp = Decimal(str(a['plan']['sl'])), Decimal(str(a['plan']['tp1']))
    if (direction == 'BUY' and not (sl < entry < tp)) or (direction == 'SELL' and not (tp < entry < sl)):
        res['message'] = 'Price moved past the setup levels since the analysis. Waiting for the next one.'
        return res
    risk_per_lot = abs(mt5.calc_profit(SYMBOL, direction, 1, entry, sl))
    lots = lots_for(funded_account.balance, risk_per_lot)
    note = '; '.join(r['text'] for r in a.get('reasons', [])[:2])[:255]

    with transaction.atomic():
        toggle = ClientAIToggle.objects.select_for_update().get(pk=ai_toggle.pk)
        if not toggle.can_trade_today() or FundedTrade.objects.filter(user=user, asset=SYMBOL, status='OPEN').exists():
            res['message'] = 'Another cycle already opened a trade.'
            return res
        t = FundedTrade.objects.create(
            funded_account=funded_account, user=user, asset=SYMBOL, direction=direction,
            entry_price=_d(entry), lot_size=lots, stop_loss=_d(sl), take_profit=_d(tp),
            profit_percent=Decimal('0'), profit_amount=Decimal('0'), status='OPEN', signal_note=note,
        )
        toggle.daily_trades_count += 1
        toggle.last_trade_date = timezone.now().date()
        toggle.save(update_fields=['daily_trades_count', 'last_trade_date'])
        ai_toggle.daily_trades_count = toggle.daily_trades_count
    res['opened'] = res['open_trade'] = trade_dict(t, q)
    res['message'] = (f"Opened {direction} {lots} lots at {_d(entry)} · SL {_d(sl)} · TP {_d(tp)} "
                      f"(risk ≈ ${_d(risk_per_lot * lots)}, strength {a['confidence']}).")
    return res


# ═══════════════════════════════════════════════════════════════
# RECORD ON THE FUNDED ACCOUNT
# ═══════════════════════════════════════════════════════════════
def stats(user):
    """Lifetime AI Gold results on this user's funded account (closed trades, from the database)."""
    _, _, FundedTrade, _ = _models()
    from django.db.models import Count, Q, Sum
    agg = FundedTrade.objects.filter(user=user, asset=SYMBOL, status__in=('WON', 'LOST')).aggregate(
        trades=Count('id'), wins=Count('id', filter=Q(status='WON')),
        pnl=Sum('profit_amount'), won=Sum('profit_amount', filter=Q(status='WON')),
        lost=Sum('profit_amount', filter=Q(status='LOST')))
    n, w = agg['trades'] or 0, agg['wins'] or 0
    return {
        'trades': n, 'wins': w, 'losses': n - w,
        'win_rate': round(w * 100 / n) if n else 0,
        'pnl': float(agg['pnl'] or 0), 'won': float(agg['won'] or 0), 'lost': float(agg['lost'] or 0),
        'open': FundedTrade.objects.filter(user=user, asset=SYMBOL, status='OPEN').count(),
    }


def history(user, limit=50):
    _, _, FundedTrade, _ = _models()
    return list(FundedTrade.objects.filter(user=user, asset=SYMBOL).order_by('-created_at')[:limit])


# ═══════════════════════════════════════════════════════════════
# AI GOLD ON MT5: real positions on the trader's MT5 account (main, demo or real)
# ═══════════════════════════════════════════════════════════════
# The positions are ordinary MT5 positions (Trade rows, source='AI_GOLD'):
#   • they show in the MT5 terminal and Live Trading like any other position, marked "AI Gold"
#   • the order engine (run_background, every second) closes them the moment price touches the S/L or T/P
#   • the background scanner (and the page, while it is open) runs tick() to look for new entries
# Scalping: 15-minute chart with the 1-hour trend, target capped at SCALP_RR × the risk so trades close fast,
# and anything still open after SCALP_MAX_HOLD is closed at the market.
# Size: RISK % of equity at the stop loss (the trader picks 0.5–5 %), limited by free margin and by
# MAX_TOTAL_RISK_X × RISK across all open AI Gold positions. Several positions can run when the entries are good.
SOURCE = 'AI_GOLD'
RISK_CHOICES = (Decimal('0.5'), Decimal('1'), Decimal('2'), Decimal('3'), Decimal('5'))
MAX_OPEN_CHOICES = (1, 2, 3, 5)
SCALP_RR = Decimal('1.5')              # take profit at most 1.5 × the risk: quick targets
SCALP_MAX_HOLD = timedelta(hours=2)
COOLDOWN = timedelta(minutes=2)        # between two new AI positions
STACK_MIN_CONFIDENCE = 65              # a second / third position only on a strong setup
MAX_TOTAL_RISK_X = 3                   # all open AI positions together risk at most 3 × the per-trade risk
MAX_DAILY_MT5 = 30
WAIT_STATES = ('EXTENDED', 'MISSED', 'INVALID')


def book_of(user, toggle):
    """(prop or None, label). Raises mt5.TradeError if the chosen account is gone."""
    from .models import PropAccount
    b = (toggle.book or 'main').strip()
    if b in ('main', '') :
        return None, 'MT5 trading account'
    if b == 'funded':
        return 'funded', 'Funded balance'
    if b.isdigit():
        p = PropAccount.objects.filter(user=user, login=int(b)).first()
        if p is None or p.status != 'ACTIVE':
            raise mt5.TradeError('The account picked for AI Gold is closed: pick another one')
        name = p.nickname or p.get_kind_display()
        return p, f"{name} #{p.login}"
    return None, 'MT5 trading account'


def accounts_for(user):
    """Accounts AI Gold can trade, for the picker."""
    from .models import FundedAccount, PropAccount
    out = [{'value': 'main', 'label': 'Main MT5 account', 'balance': float(mt5.get_metrics(user)['balance'])}]
    for p in PropAccount.objects.filter(user=user, status='ACTIVE').order_by('kind', 'created_at'):
        kind = {'demo': 'Demo', 'real': 'Real', 'challenge': 'Challenge'}.get(p.kind, p.kind)
        out.append({'value': str(p.login), 'label': f"{kind} · {p.nickname or p.login} (1:{p.leverage})", 'balance': float(p.balance)})
    f = FundedAccount.objects.filter(user=user).first()
    if f and f.balance > 0:
        out.append({'value': 'funded', 'label': 'Funded balance (88% retention)', 'balance': float(f.balance)})
    return out


def _ai_positions(user, prop, sources=None):
    from .models import Trade
    return list(Trade.objects.filter(user=user, status='OPEN', source__in=sources or (SOURCE,), prop=prop).select_related('asset', 'prop'))


def all_sources():
    from .gold_links import SOURCE as LINK_SOURCE
    return (SOURCE, LINK_SOURCE)


def position_dict(t):
    s = mt5.position_snapshot(t)
    return {'id': t.id, 'ticket': mt5.ticket_for(t), 'symbol': t.asset.symbol if t.asset else SYMBOL, 'direction': t.direction, 'lots': float(t.stake or 0),
            'entry': float(t.entry_price or 0), 'current': float(s['current']), 'pnl': float(s['profit']),
            'sl': float(t.stop_loss) if t.stop_loss else None, 'tp': float(t.take_profit) if t.take_profit else None,
            'opened': t.date_opened.isoformat() if t.date_opened else None}


def closed_dict(t):
    pnl = float(t.pnl or 0)
    return {'id': t.id, 'ticket': mt5.ticket_for(t), 'symbol': t.asset.symbol if t.asset else SYMBOL,
            'direction': t.direction, 'lots': float(t.stake or 0),
            'entry': float(t.entry_price or 0), 'exit': float(t.exit_price or 0), 'profit': pnl,
            'reason': t.close_reason or '', 'status': 'WON' if pnl > 0 else 'LOST',
            'closed': t.date_closed.isoformat() if t.date_closed else None}


def mt5_stats(user, prop):
    from .models import Trade
    from django.db.models import Count, Q, Sum
    qs = Trade.objects.filter(user=user, source__in=all_sources(), prop=prop, parent__isnull=True).exclude(status='OPEN')
    agg = qs.aggregate(n=Count('id'), w=Count('id', filter=Q(pnl__gt=0)), pnl=Sum('pnl'))
    n, w = agg['n'] or 0, agg['w'] or 0
    return {'trades': n, 'wins': w, 'losses': n - w, 'win_rate': round(w * 100 / n) if n else 0, 'pnl': float(agg['pnl'] or 0)}


def _risk_of(t):
    if not t.stop_loss:
        return Decimal('0')
    sym = t.asset.symbol if getattr(t, 'asset', None) else SYMBOL
    return abs(mt5.calc_profit(sym, t.direction, Decimal(str(t.stake)), Decimal(str(t.entry_price)), Decimal(str(t.stop_loss))))


def size_lots(equity, free_margin, risk_pct, risk_per_lot, margin_per_lot, room, symbol=SYMBOL):
    """Lots so that the stop loss costs risk_pct % of equity, within free margin (80 %) and the total-risk room."""
    spec = mt5.SPECS[symbol]
    step = Decimal(str(getattr(spec, 'volume_step', '0.01') or '0.01'))
    vmin = Decimal(str(getattr(spec, 'volume_min', '0.01') or '0.01'))
    vmax = Decimal(str(getattr(spec, 'volume_max', '100') or '100'))
    if risk_per_lot <= 0:
        return Decimal('0')
    budget = min(Decimal(str(equity)) * Decimal(str(risk_pct)) / 100, room)
    lots = budget / risk_per_lot
    if margin_per_lot > 0:
        lots = min(lots, Decimal(str(free_margin)) * Decimal('0.8') / margin_per_lot)
    lots = (lots / step).to_integral_value(rounding=ROUND_DOWN) * step
    lots = min(lots, vmax)
    return lots if lots >= vmin else Decimal('0')


def _close_stale(user, prop, max_hold=SCALP_MAX_HOLD):
    """Scalps that have not reached S/L or T/P after max_hold close at the market."""
    done = []
    for t in _ai_positions(user, prop, all_sources()):
        if t.date_opened and timezone.now() - t.date_opened >= max_hold:
            try:
                mt5.close_position(user, t.id, reason='TIME')
                done.append(t.id)
            except mt5.TradeError as e:
                logger.info(f'AI Gold time exit #{t.id}: {e}')
    return done


def _today_count(user, prop):
    from .models import Trade
    start = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)
    return Trade.objects.filter(user=user, source=SOURCE, prop=prop, parent__isnull=True, date_opened__gte=start).count()


NO_SIDE_MIN_CONFIDENCE = 75   # with no daily-AI side, 15m entries averaged -0.12R vs -0.05R with it (gold 2021-2026)
NEWS_BEFORE, NEWS_AFTER = timedelta(minutes=20), timedelta(minutes=15)


def news_blackout():
    """Message when a big USD release is minutes away or just out (spreads widen, stops get run), else ''.
    Desks flatten or wait around these; the scalper does the same and trades the move after it settles."""
    try:
        from datetime import datetime, timezone as dt_tz
        from .calendar_feed import get_calendar
        from . import news_history as nh
        now = datetime.now(dt_tz.utc)
        for e in get_calendar(3).get('events') or []:
            key, d = nh.classify(e.get('event'), e.get('currency')), e.get('date')
            if key in nh.BIG and e.get('currency') == 'USD' and isinstance(d, datetime) and now - NEWS_AFTER <= d <= now + NEWS_BEFORE:
                mins = int((d - now).total_seconds() // 60)
                label = nh.EVENTS[key][0]
                return (f'{label} in {mins} min: big players wait for the release, AI Gold waits too.' if mins > 0 else
                        f'{label} just came out: waiting {int((d + NEWS_AFTER - now).total_seconds() // 60) + 1} min for the spike to settle.')
    except Exception as e:
        logger.warning(f'news blackout check: {e}')
    return ''


def run_mt5_cycle(user, toggle):
    """One look at the market for this trader. Returns {'message', 'opened' (position dict or None), 'linked'}.
    With the basket on, a new gold trade is followed on the markets that historically move with / against gold."""
    res = _gold_cycle(user, toggle)
    res.setdefault('linked', [])
    g = res.get('opened')
    if g and getattr(toggle, 'follow_links', False):
        try:
            res['linked'] = follow_links(user, toggle, g)
        except Exception as e:
            logger.warning(f'AI Gold basket follow for {user.id} failed: {e}')
        done = [f"{x['direction']} {x['symbol']}" for x in res['linked'] if x.get('opened')]
        if done:
            res['message'] = res.get('message', '') + ' Linked: ' + ', '.join(done) + '.'
    return res


def follow_links(user, toggle, gold):
    """Open the linked markets after gold opened `gold` (position dict). Returns one row per linked market."""
    from . import chart_scanner, gold_links as gl
    from .models import Trade
    prop, label = book_of(user, toggle)
    if prop == 'funded':
        return []
    tf = toggle.scalp_tf or '15m'
    entry_g, sl_g = Decimal(str(gold['entry'])), Decimal(str(gold['sl'] or 0))
    if not sl_g:
        return []
    k = gl.stop_in_atrs(abs(entry_g - sl_g), tf)
    risk_pct = Decimal(str(toggle.risk_pct or 2)) * gl.LINK_RISK_SHARE
    out = []
    for row in gl.linked():
        sym = row['symbol']
        side = gl.side_for(row, gold['direction'])
        r = {'symbol': sym, 'direction': side, 'corr': row['corr'], 'opened': None}
        try:
            if sym not in mt5.SPECS:
                r['why'] = 'not on this server'
                out.append(r)
                continue
            open_all = _ai_positions(user, prop, all_sources())
            same = [t for t in open_all if t.asset and t.asset.symbol == sym]
            if same:
                r['why'] = 'already has a position' if all(t.direction == side for t in same) else 'open the other way (no hedging)'
                out.append(r)
                continue
            mt5.require_market_open(sym)
            q = mt5.live_quote(sym)
            if q is None:
                r['why'] = 'no live price'
                out.append(r)
                continue
            if tf not in FAST_TFS:
                a = chart_scanner.analyse(sym, STYLE)
                if a.get('ok') and a.get('signal') in ('BUY', 'SELL') and a['signal'] != side:
                    r['why'] = f"its own chart says {a['signal']}"
                    out.append(r)
                    continue
            atr_s = gl.atr(chart_scanner.candles_for(sym, tf)['candles'])
            if not atr_s:
                r['why'] = 'not enough chart history'
                out.append(r)
                continue
            spec = mt5.SPECS[sym]
            entry = q.ask if side == 'BUY' else q.bid
            sgn = 1 if side == 'BUY' else -1
            dist = Decimal(str(atr_s * k))
            sl = (entry - sgn * dist).quantize(spec.point)
            tp = (entry + sgn * dist * Decimal(str(SCALP_RR))).quantize(spec.point)
            m = mt5.get_metrics(user, prop)
            room = Decimal(str(m['equity'])) * Decimal(str(toggle.risk_pct or 2)) / 100 * MAX_TOTAL_RISK_X \
                - sum((_risk_of(t) for t in open_all), Decimal('0'))
            risk_per_lot = abs(mt5.calc_profit(sym, side, 1, entry, sl))
            margin_per_lot = mt5.calc_margin(sym, 1, entry, user=user, prop=prop)
            lots = size_lots(m['equity'], m['free_margin'], risk_pct, risk_per_lot, margin_per_lot, room, symbol=sym)
            if lots <= 0:
                r['why'] = 'no risk room left'
                out.append(r)
                continue
            t = mt5.open_position(user, sym, side, lots, sl=sl, tp=tp, prop=prop)
            Trade.objects.filter(pk=t.pk).update(source=gl.SOURCE)
            t.source = gl.SOURCE
            r['opened'] = position_dict(t)
        except mt5.TradeError as e:
            r['why'] = str(e)
        out.append(r)
    return out


def _gold_cycle(user, toggle):
    from .models import Trade
    try:
        prop, label = book_of(user, toggle)
    except mt5.TradeError as e:
        return {'message': str(e), 'opened': None}
    if prop == 'funded':
        return {'message': '', 'opened': None}
    if prop is None or prop.kind == 'real':                  # own money: KYC first, as for manual trades
        from .views import user_has_approved_kyc
        if not user_has_approved_kyc(user):
            return {'message': 'Verify your identity (KYC) to let AI Gold trade real money, or pick a demo account.', 'opened': None}
    _close_stale(user, prop, _max_hold(toggle))
    open_now = _ai_positions(user, prop)
    max_open = max(1, min(int(toggle.max_open or 1), max(MAX_OPEN_CHOICES)))
    if len(open_now) >= max_open:
        return {'message': f'{len(open_now)} AI Gold position(s) running: waiting for their take profit or stop loss.', 'opened': None}
    if (toggle.scalp_tf or '15m') not in FAST_TFS and _today_count(user, prop) >= MAX_DAILY_MT5:
        return {'message': f'Daily limit of {MAX_DAILY_MT5} AI Gold trades reached. It starts again tomorrow.', 'opened': None}
    last = Trade.objects.filter(user=user, source=SOURCE, prop=prop).order_by('-date_opened').values_list('date_opened', flat=True).first()
    if last and timezone.now() - last < COOLDOWN and (toggle.scalp_tf or '15m') not in FAST_TFS:
        return {'message': 'Waiting a moment before the next entry.', 'opened': None}
    try:
        mt5.require_market_open(SYMBOL)
    except mt5.TradeError as e:
        return {'message': f'{e}. AI Gold waits for the market to open.', 'opened': None}
    q = mt5.live_quote(SYMBOL)
    if q is None:
        return {'message': 'No live gold price right now. Waiting.', 'opened': None}
    if (toggle.scalp_tf or '15m') in FAST_TFS:
        return _fast_cycle(user, toggle, prop, label, q, open_now)

    from . import chart_scanner
    a = chart_scanner.analyse(SYMBOL, STYLE)
    if not a.get('ok'):
        return {'message': 'Gold chart not available right now. Waiting.', 'opened': None}
    direction, plan = a.get('signal'), a.get('plan')
    if (a.get('brain') or {}).get('against_daily'):
        side = 'BUY' if a['brain']['daily_side'] > 0 else 'SELL'
        return {'message': f"The 15-minute chart leans the other way, but the daily AI says {side}. Over 17 years of gold, "
                           f"trades against the daily AI lost about twice as much, so AI Gold waits.", 'opened': None}
    if direction not in ('BUY', 'SELL') or not plan:
        return {'message': f"No clear scalp setup on the 15-minute chart (strength {a.get('confidence')}). Waiting.", 'opened': None}
    if plan.get('stop_ok') is False:
        return {'message': 'Setup found but the nearest swing is too far for a safe stop. Skipped.', 'opened': None}
    brain = a.get('brain') or {}
    if not brain.get('daily_side') and (a.get('confidence') or 0) < NO_SIDE_MIN_CONFIDENCE:
        return {'message': f"{direction} setup, but the daily AI has no side today: AI Gold only scalps without it on very strong "
                           f"setups (strength {a.get('confidence')}, needs {NO_SIDE_MIN_CONFIDENCE}). Waiting.", 'opened': None}
    coach = a.get('coach') or {}
    if coach.get('side') and coach['side'] != direction:
        return {'message': f'{direction} setup runs against the swing structure. Skipped.', 'opened': None}
    if coach.get('side') == direction and coach.get('state') in WAIT_STATES:
        return {'message': f"{direction} setup but price is {coach.get('state', '').lower()}: waiting for a better entry.", 'opened': None}
    if any(t.direction != direction for t in open_now):
        return {'message': f'{direction} signal while the open AI trades are the other way: no hedging, waiting.', 'opened': None}
    if open_now and (a.get('confidence') or 0) < STACK_MIN_CONFIDENCE:
        return {'message': f"Adding a position needs a strong setup (strength {a.get('confidence')}, needs {STACK_MIN_CONFIDENCE}). Waiting.", 'opened': None}

    entry = q.ask if direction == 'BUY' else q.bid
    sl = Decimal(str(plan['sl']))
    sgn = 1 if direction == 'BUY' else -1
    risk_px = (entry - sl) * sgn
    if risk_px <= 0:
        return {'message': 'Price moved past the stop level since the analysis. Waiting.', 'opened': None}
    tp_plan = Decimal(str(plan['tp1']))
    tp = entry + sgn * min(abs(tp_plan - entry), risk_px * SCALP_RR)
    return _open_scalp(user, toggle, prop, label, direction, entry, sl, tp, open_now, f"strength {a.get('confidence')}")


def _open_scalp(user, toggle, prop, label, direction, entry, sl, tp, open_now, note):
    """Size by risk and open. Shared by the 15-minute AI and the fast scalper."""
    from .models import Trade
    sgn = 1 if direction == 'BUY' else -1
    risk_px = (entry - sl) * sgn
    spec = mt5.SPECS[SYMBOL]
    sl, tp = sl.quantize(spec.point), tp.quantize(spec.point)
    m = mt5.get_metrics(user, prop)
    risk_pct = Decimal(str(toggle.risk_pct or 2))
    room = Decimal(str(m['equity'])) * risk_pct / 100 * MAX_TOTAL_RISK_X - sum((_risk_of(t) for t in _ai_positions(user, prop, all_sources())), Decimal('0'))
    risk_per_lot = abs(mt5.calc_profit(SYMBOL, direction, 1, entry, sl))
    margin_per_lot = mt5.calc_margin(SYMBOL, 1, entry, user=user, prop=prop)
    lots = size_lots(m['equity'], m['free_margin'], risk_pct, risk_per_lot, margin_per_lot, room)
    if lots <= 0:
        return {'message': f"Balance too small for this stop at {risk_pct}% risk (stop ${risk_px:.2f} away). Waiting.", 'opened': None}
    try:
        t = mt5.open_position(user, SYMBOL, direction, lots, sl=sl, tp=tp, prop=prop)
    except mt5.TradeError as e:
        return {'message': f'Could not open: {e}', 'opened': None}
    Trade.objects.filter(pk=t.pk).update(source=SOURCE)
    t.source = SOURCE
    risk = risk_per_lot * lots
    return {'opened': position_dict(t),
            'message': (f"Opened {direction} {lots} lots at {entry} · SL {sl} · TP {tp} on {label} "
                        f"(risk ≈ ${risk:.2f}, {risk_pct}% · {note}).")}


# ── fast scalper: 1-minute / 5-minute candles, liquidity sweeps, engulfing and rejection candles ──
FAST_TFS = ('1m', '5m')


def _max_hold(toggle):
    from . import fast_scalp as fs
    tf = toggle.scalp_tf or '15m'
    if tf in FAST_TFS:
        return timedelta(minutes=fs.HOLD[tf] * (1 if tf == '1m' else 5))
    return SCALP_MAX_HOLD
TF_CHOICES = ('15m', '5m', '1m')


def _today_loss(user, prop):
    from .models import Trade
    from django.db.models import Sum
    start = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)
    v = Trade.objects.filter(user=user, source=SOURCE, prop=prop, parent__isnull=True, date_closed__gte=start) \
        .exclude(status='OPEN').aggregate(s=Sum('pnl'))['s'] or 0
    return -Decimal(str(v)) if v < 0 else Decimal('0')


def _fast_cycle(user, toggle, prop, label, q, open_now):
    from django.core.cache import cache
    from . import chart_scanner, fast_scalp as fs
    tf = toggle.scalp_tf
    if not toggle.fast_ack_at:
        return {'message': 'Confirm the fast scalper\'s tested results in the settings to start it.', 'opened': None}
    if _today_count(user, prop) >= fs.MAX_DAILY:
        return {'message': f'Daily limit of {fs.MAX_DAILY} fast scalps reached. It starts again tomorrow.', 'opened': None}
    m = mt5.get_metrics(user, prop)
    one_r = Decimal(str(m['equity'])) * Decimal(str(toggle.risk_pct or 2)) / 100
    if one_r > 0 and _today_loss(user, prop) >= one_r * fs.DAILY_LOSS_R:
        return {'message': f'Daily loss stop: {fs.DAILY_LOSS_R} trades\' worth of risk lost today. The fast scalper rests until tomorrow.', 'opened': None}
    news = news_blackout()
    if news:
        return {'message': news, 'opened': None}
    spread = float(q.ask - q.bid)
    candles = chart_scanner.candles_for(SYMBOL, tf)['candles']
    r = fs.read(candles, spread)
    if not r.get('side'):
        return {'message': f"{tf} chart: {r.get('why', 'waiting')}. Watching.", 'opened': None}
    key = f'ag:fast:{user.id}:{getattr(prop, "id", 0)}:{tf}'
    if cache.get(key) == r['time']:
        return {'message': f"{r['label']} on the last {tf} candle already traded. Waiting for the next candle.", 'opened': None}
    direction = r['side']
    if any(t.direction != direction for t in open_now):
        return {'message': f'{direction} trigger while the open AI trades are the other way: no hedging, waiting.', 'opened': None}
    p = r['plan']
    entry = q.ask if direction == 'BUY' else q.bid
    sgn = 1 if direction == 'BUY' else -1
    sl = Decimal(str(round(p['sl'], 2)))
    risk_px = (entry - sl) * sgn
    if risk_px <= 0:
        return {'message': 'Price already went past the stop. Skipped.', 'opened': None}
    tp = entry + sgn * risk_px * Decimal(str(fs.RR))
    res = _open_scalp(user, toggle, prop, label, direction, entry, sl, tp, open_now, f"{tf} {r['label'].lower()}")
    if res.get('opened'):
        cache.set(key, r['time'], 3600)          # one entry per trigger candle
    return res


def tick_fast():
    """Background, every ~15 s: only traders on the 1m / 5m fast scalper."""
    from .models import ClientAIToggle
    from .membership import can_auto_trade
    n = 0
    for tg in ClientAIToggle.objects.filter(is_active=True, scalp_tf__in=FAST_TFS).exclude(book='funded').select_related('user'):
        try:
            if can_auto_trade(tg.user) and run_mt5_cycle(tg.user, tg).get('opened'):
                n += 1
        except Exception as e:
            logger.warning(f'AI Gold fast tick for {tg.user_id} failed: {e}')
    return n


def safe_tick_fast():
    try:
        return tick_fast()
    except Exception as e:
        logger.warning(f'AI Gold fast tick failed: {e}')
        return 0


def tick_all():
    """Background: one cycle for every trader with AI Gold switched on (MT5 accounts)."""
    from .models import ClientAIToggle
    from .membership import can_auto_trade
    n = 0
    for tg in ClientAIToggle.objects.filter(is_active=True).exclude(book='funded').select_related('user'):
        try:
            if not can_auto_trade(tg.user):
                ClientAIToggle.objects.filter(pk=tg.pk).update(is_active=False)
                continue
            if run_mt5_cycle(tg.user, tg).get('opened'):
                n += 1
        except Exception as e:
            logger.warning(f'AI Gold tick for {tg.user_id} failed: {e}')
    return n


def safe_tick_all():
    try:
        return tick_all()
    except Exception as e:
        logger.warning(f'AI Gold tick failed: {e}')
        return 0
