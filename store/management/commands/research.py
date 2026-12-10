"""
python manage.py research XAUUSD --tf 1d,4h,1h,15m  build the brains from stored history and print what they learned
                                                    (daily first: the others use the daily brain's side)
python manage.py research --all                     every stored series (15m, 1h, 4h, 1d)
python manage.py research XAUUSD --tf 15m --show    print a saved brain
"""
from django.core.management.base import BaseCommand

from store import research as R


class Command(BaseCommand):
    help = 'Let the AI study the stored history (store/research.py)'

    def add_arguments(self, p):
        p.add_argument('symbols', nargs='?', default='')
        p.add_argument('--tf', default='1d,4h,1h,15m')
        p.add_argument('--all', action='store_true')
        p.add_argument('--show', action='store_true')

    def handle(self, *a, symbols='', tf='1d,4h,1h,15m', all=False, show=False, **kw):
        out = self.stdout.write
        if all:
            out(f"Built: {', '.join(R.build_all(log=out)) or 'nothing (no stored history)'}")
            return
        for sym in [s.strip().upper() for s in symbols.split(',') if s.strip()]:
            for t in [x.strip() for x in tf.split(',') if x.strip()]:
                if show:
                    b = R.brain(sym, t)
                    if not b:
                        out(f'{sym} {t}: no brain yet'); continue
                    out(f"{sym} {t}: {b['candles']} candles, {b['years']} years, built {b['built_at']}")
                    for k, r in sorted(b['rules'].items(), key=lambda kr: -kr[1].get('weight', 0))[:15]:
                        if r.get('weight'):
                            out(f"  {r['name']:42} weight {r['weight']:.2f}  test {r['test']['avg_r']:+.3f}R  win {r['test']['win']}%  ({r['test']['n']})")
                    for p in b['patterns'][:10]:
                        out(f"  pattern {R.describe_pattern(p['key'])}: next 3 {p['next3_atr']:+.2f} ATR ({p['n']}x, z {p['z']})")
                    for k, s in b['news'].items():
                        out(f"  news {k}: first candle up {s['first_up']}% · {s['size_atr']}× normal · keeps going after 3 candles {s['cont3']}% ({s['n']} releases)")
                    continue
                try:
                    R.build(sym, t, log=out)
                except Exception as e:
                    out(self.style.ERROR(f'{sym} {t}: {e}'))
