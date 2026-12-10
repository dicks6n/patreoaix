"""
python manage.py history --show
python manage.py history --backfill XAUUSD,EURUSD --tf 15m,1h,1d --years 10        (Deriv)
python manage.py history --update                                                (new candles for every stored series)
python manage.py history --import FILE.csv --symbol XAUUSD --tf 1m [--tz -5] [--resample 5m,15m,1h,4h,1d]
python manage.py history --import FOLDER_OR_ZIPS --symbol XAUUSD --tf 1m --tz -5 --resample 5m,15m,30m,1h,4h,1d
    (a folder of HistData downloads: every .zip / .csv inside, any year)
python manage.py history --resample XAUUSD --from 1m --to 5m,15m,1h
"""
from django.core.management.base import BaseCommand

from store import history as H


class Command(BaseCommand):
    help = 'Years of candles for the AI research engine (store/history.py)'

    def add_arguments(self, p):
        p.add_argument('--show', action='store_true')
        p.add_argument('--install-packs', action='store_true', help='merge history_pack/*.zip into the store (also runs on migrate)')
        p.add_argument('--backfill', help='symbols, comma separated')
        p.add_argument('--tf', default='15m,1h,1d')
        p.add_argument('--years', type=float, default=5)
        p.add_argument('--update', action='store_true')
        p.add_argument('--import', dest='imp', help='CSV file, .zip, folder, or pattern like "data/*.zip"')
        p.add_argument('--symbol')
        p.add_argument('--tz', type=float, default=0, help="the CSV's time zone in hours (HistData: -5)")
        p.add_argument('--resample', help='after import: build these timeframes; or a symbol with --from/--to')
        p.add_argument('--from', dest='src')
        p.add_argument('--to')

    def handle(self, *a, show=False, backfill=None, tf='15m,1h,1d', years=5, update=False, imp=None, symbol=None,
               tz=0, resample=None, src=None, to=None, **kw):
        out = self.stdout.write
        if kw.get('install_packs'):
            done = H.install_packs(log=out, force=True)
            out(f'Installed {len(done)} files from history_pack/')
            return
        if backfill:
            for sym in [s.strip().upper() for s in backfill.split(',') if s.strip()]:
                for t in [x.strip() for x in tf.split(',') if x.strip()]:
                    out(f'{sym} {t}: downloading {years} years from Deriv …')
                    try:
                        n = H.backfill(sym, t, years, log=out)
                        out(self.style.SUCCESS(f'{sym} {t}: {n} candles stored'))
                    except Exception as e:
                        out(self.style.ERROR(f'{sym} {t}: {e}'))
        if imp:
            if not symbol:
                return out(self.style.ERROR('--symbol is required with --import'))
            H.import_csv(imp, symbol.upper(), tf.split(',')[0], log=out, tz_offset_hours=tz)
            if resample:
                for t in resample.split(','):
                    out(f'  → {t}: {H.resample(symbol.upper(), tf.split(",")[0], t.strip())} candles')
        elif resample and src and to:
            for t in to.split(','):
                out(f'{resample.upper()} {src} → {t}: {H.resample(resample.upper(), src, t.strip())} candles')
        if update:
            for row in H.coverage():
                try:
                    out(f"{row['symbol']} {row['tf']}: +{H.update(row['symbol'], row['tf'])}")
                except Exception as e:
                    out(f"{row['symbol']} {row['tf']}: {e}")
        if show or not any((backfill, imp, update, resample)):
            rows = H.coverage()
            if not rows:
                out('No history yet. Start with: python manage.py history --backfill XAUUSD --tf 15m,1h,1d --years 10')
            for r in rows:
                out(f"{r['symbol']:8} {r['tf']:4} {r['bars']:>9} candles  {r['from']} → {r['to']}  ({r['years']} y)"
                    f"{'  volume' if r['volume'] else ''}  {r['kb']} KB")
