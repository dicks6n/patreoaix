# store/management/commands/scalp_backtest.py
"""
Replay the 1m / 5m fast gold scalper (store/fast_scalp.py) on the candle history.

    python manage.py scalp_backtest                  # 5m, every year in the history store
    python manage.py scalp_backtest --tf 1m --spread 0.25 --from 2021

Prints trades, win rate and the average result in R (risk units) after the spread,
per trigger, session and year. Update fast_scalp.MEASURED with what it prints.
"""
from datetime import datetime, timezone

from django.core.management.base import BaseCommand

from store import fast_scalp as fs
from store import history as H


class Command(BaseCommand):
    help = 'Backtest the 1m / 5m fast gold scalper on the history store'

    def add_arguments(self, parser):
        parser.add_argument('--symbol', default='XAUUSD')
        parser.add_argument('--tf', default='5m', choices=fs.TIMEFRAMES)
        parser.add_argument('--spread', type=float, default=fs.SPREAD)
        parser.add_argument('--from', dest='year', type=int, default=None)
        parser.add_argument('--no-trend', action='store_true', help='Also take triggers against the 50-candle trend')

    def handle(self, *args, **o):
        data = H.load(o['symbol'], o['tf'])
        if data is None or not len(data['t']):
            self.stderr.write(f"No {o['symbol']} {o['tf']} history. Import or install it first (manage.py history).")
            return
        start = int(datetime(o['year'], 1, 1, tzinfo=timezone.utc).timestamp()) if o['year'] else None
        s = fs.summary(fs.backtest(data, o['tf'], spread=o['spread'], trend_filter=not o['no_trend'], start=start))
        if not s['trades']:
            self.stdout.write('No trades.')
            return
        self.stdout.write(f"{o['symbol']} {o['tf']}: {s['trades']} trades · win {s['win_rate']}% · average {s['avg_r']:+.3f}R after a {o['spread']} spread")
        for title, part in (('trigger', s['by_trigger']), ('session', s['by_session']), ('year', s['by_year'])):
            self.stdout.write(f'  by {title}:')
            for k, v in part.items():
                self.stdout.write(f"    {k:<10} {v['trades']:>7} trades  win {v['win_rate']:>5}%  {v['avg_r']:+.3f}R")
