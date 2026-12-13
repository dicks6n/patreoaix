# store/management/commands/signal_scanner.py
"""
Background AI signal scanner.

    python manage.py signal_scanner                 # runs forever, every 60 s
    python manage.py signal_scanner --once          # one pass (cron-friendly)
    python manage.py signal_scanner --interval 120 --styles intraday,swing

Each pass runs every scanner on every market for each trading style that has
subscribers (intraday is always scanned), records new A / A+ setups, notifies
subscribed users, and checks open signals against the candles that came after.
"""
import time

from django.core.management.base import BaseCommand

from store import signal_alerts as sa
from store import signal_engine as se
from store.models import SignalAlertSubscription


class Command(BaseCommand):
    help = 'Scan all markets in the background and notify users of strong AI confluence setups'

    def add_arguments(self, parser):
        parser.add_argument('--once', action='store_true', help='Run one pass and exit')
        parser.add_argument('--interval', type=int, default=60, help='Seconds between passes (default 60)')
        parser.add_argument('--styles', default='', help='Comma-separated styles to scan (default: intraday + every style with subscribers)')

    def handle(self, *args, **opts):
        self.stdout.write(self.style.SUCCESS('🧠 AI signal scanner started'))
        while True:
            started = time.time()
            try:
                self.run_pass(opts['styles'])
            except Exception as e:
                self.stderr.write(f'Scanner pass failed: {e}')
            if opts['once']:
                break
            # between passes: the 1m / 5m gold scalper looks every 15 s (a 1-minute candle is gone in 60)
            from store import ai_gold
            end = started + max(5, opts['interval'])
            while time.time() < end:
                n = ai_gold.safe_tick_fast()
                if n:
                    self.stdout.write(f'   ⚡ fast gold scalps opened: {n}')
                time.sleep(max(1, min(15, end - time.time())))

    def run_pass(self, styles_opt):
        if styles_opt:
            styles = [s.strip() for s in styles_opt.split(',') if s.strip()]
        else:
            styles = sorted({'intraday'} | set(SignalAlertSubscription.objects.filter(enabled=True).values_list('style', flat=True)))
        latest = ([], {})
        for style in styles:
            t0 = time.time()
            results, strength = se.scan_all(style)
            if style == 'intraday':
                latest = (results, strength)
            sa.save_snapshot(style, results, strength, 'worker')
            new = sa.record_signals(results, style)
            from store import telegram_bot
            telegram_bot.safe(telegram_bot.post_scan, results, style)
            strong = sum(1 for r in results if r['strong'])
            self.stdout.write(f'[{time.strftime("%H:%M:%S")}] {style}: {len(results)} markets, {strong} strong, '
                              f'{len(new)} new ({time.time() - t0:.1f}s)')
            for s in new:
                self.stdout.write(self.style.SUCCESS(f'   ➜ {s.grade} {s.direction} {s.symbol} {s.timeframe} @ {s.entry} '
                                                     f'SL {s.stop_loss} TP {s.take_profit} — notified {s.notified}'))
        from store import history, research               # years of candles (hourly) + what the AI learned from them (weekly)
        history.safe_update_all()
        built = research.safe_weekly()
        if built:
            self.stdout.write(f"   🧠 history studied: {', '.join(built)}")
        from store import ai_gold                          # AI Gold scalper on MT5 accounts (toggle on, page open or not)
        n = ai_gold.safe_tick_all()
        if n:
            self.stdout.write(f'   🥇 AI Gold positions opened: {n}')
        closed = sa.update_outcomes()
        for s in closed:
            self.stdout.write(f'   ✓ {s.symbol} {s.direction} {s.outcome} {s.result_r:+.2f}R')
        from store import free_signals                     # free members: delayed signal of the day, "Pro got it at"
        n = free_signals.safe_tick(closed)
        if n:
            self.stdout.write(f'   🔓 free-member notices sent: {n}')
        from store import bot_engine                       # bots: report closed trades, daily loss limit
        bot_engine.safe(bot_engine.tick)
        n = bot_engine.safe(bot_engine.strategy_tick)       # customers' own deployed strategies (Strategy Lab)
        if n:
            self.stdout.write(f'   🧪 strategy trades opened: {n}')
        from store import price_alerts                     # "tell me when gold reaches 4,050"
        for w in price_alerts.safe_check():
            self.stdout.write(f'   🔔 price alert {w.user} {w.symbol} {w.condition} {w.price}')
        from store import p2p                              # cancel unpaid P2P orders whose timer ran out
        p2p.safe_expire()
        from store import p2p_rates                        # margin ads follow the live market
        p2p_rates.safe_refresh()
        from store import journal                          # Monday: weekly AI review of every trader's journal
        n = journal.safe_weekly()
        if n:
            self.stdout.write(f'   📒 weekly trading reviews sent: {n}')
        from store import ai_learning                      # learn from the closed signals (once a day)
        ai_learning.safe_daily()
        from store import academy_examples                 # real candlestick examples for the academy (daily)
        academy_examples.safe_daily()
        from store import news_history                     # release history + reactions (at most hourly)
        news_history.safe_tick()
        from store import news_email                       # NFP / CPI / FOMC prediction + result emails (batches)
        n = news_email.safe_tick()
        if n:
            self.stdout.write(f'   ✉ news emails sent: {n}')
        from store import public_pages                     # Sunday outlook / Saturday recap on /blog/
        for post in public_pages.safe_weekly():
            self.stdout.write(f'   📝 blog: {post.title}')
        from store import telegram_schedule                # morning brief, pulse, news alerts, daily / weekly results
        for name in telegram_schedule.safe_run(*latest):
            self.stdout.write(f'   ✈ Telegram {name} posted')
