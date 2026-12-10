# store/history.py
"""
Price history store: years of candles per market and timeframe, kept on disk so the AI can study them.

    history/<SYMBOL>_<tf>.npz      arrays t (epoch, candle open), o, h, l, c, v      (folder is not in git)

Sources
  • Deriv candles (keyless, works from the hosting server):    backfill(symbol, tf, years)
  • Any CSV you download yourself, e.g. 20–30 years of 1-minute data from Dukascopy or HistData:
        import_csv(path, symbol, tf)        (formats detected automatically, see _parse_row)
  • Bigger timeframes are built from smaller ones:              resample(symbol, '1m', '15m')
  • The background worker keeps every stored series up to date: safe_update_all() (hourly)

    python manage.py history --backfill XAUUSD,EURUSD --tf 15m,1h,1d --years 10
    python manage.py history --import XAUUSD_M1.csv --symbol XAUUSD --tf 1m --resample 5m,15m,1h,4h,1d
    python manage.py history --show

Volume: Deriv candles carry none; forex / spot gold have no central volume anyway. CSV files with tick volume
(Dukascopy, HistData, MT4/MT5 exports) keep it, and the volume indicators then switch on in research.
"""
import csv
import glob
import json
import logging
import os
import time
from datetime import datetime, timezone as dt_tz

import numpy as np
from django.conf import settings

logger = logging.getLogger(__name__)

TF_SEC = {'1m': 60, '5m': 300, '15m': 900, '30m': 1800, '1h': 3600, '4h': 14400, '1d': 86400}
DERIV_GRAN = {60, 120, 180, 300, 600, 900, 1800, 3600, 7200, 14400, 28800, 86400}
CHUNK = 5000                      # Deriv returns at most 5000 candles per request
KEYS = ('t', 'o', 'h', 'l', 'c', 'v')


def folder():
    d = os.path.join(settings.BASE_DIR, 'history')
    os.makedirs(d, exist_ok=True)
    return d


def path_for(symbol, tf):
    return os.path.join(folder(), f'{symbol.upper()}_{tf}.npz')


def load(symbol, tf):
    """{'t','o','h','l','c','v'} numpy arrays (oldest first) or None."""
    p = path_for(symbol, tf)
    if not os.path.exists(p):
        return None
    with np.load(p) as z:
        return {k: z[k] for k in KEYS}


def save(symbol, tf, data):
    order = np.argsort(data['t'], kind='stable')
    t = np.asarray(data['t'], dtype=np.int64)[order]
    keep = np.r_[True, t[1:] != t[:-1]]                  # one candle per time
    out = {k: np.asarray(data[k], dtype=np.int64 if k == 't' else np.float64)[order][keep] for k in KEYS}
    tmp = path_for(symbol, tf) + '.tmp.npz'
    np.savez_compressed(tmp, **out)
    os.replace(tmp, path_for(symbol, tf))
    return len(out['t'])


def merge(symbol, tf, rows):
    """Add rows ([(t, o, h, l, c, v)] or dict of arrays); later values win for the same time."""
    if isinstance(rows, dict):
        new = {k: np.asarray(rows[k]) for k in KEYS}
    else:
        if not rows:
            return (len(load(symbol, tf)['t']) if load(symbol, tf) else 0)
        arr = np.asarray(rows, dtype=float)
        new = {k: arr[:, i] for i, k in enumerate(KEYS)}
    old = load(symbol, tf)
    if old is not None:
        data = {k: np.concatenate([new[k], old[k]]) for k in KEYS}     # new first: save() keeps the first of a time
    else:
        data = new
    return save(symbol, tf, data)


# ═══════════════════════════════════════════════════════════════
# PACKS SHIPPED IN THE REPO (history_pack/*.zip) → installed on migrate
# ═══════════════════════════════════════════════════════════════
def pack_dir():
    return os.path.join(settings.BASE_DIR, 'history_pack')


def install_packs(log=print, force=False):
    """Install every history_pack/*.zip once (again when the zip changes). Candles are MERGED: the pack wins for its
    own dates, candles the site added later (hourly updates) are kept. Brains (brain_*.json) are copied."""
    import hashlib
    import re
    import zipfile
    done = []
    for zpath in sorted(glob.glob(os.path.join(pack_dir(), '*.zip'))):
        with open(zpath, 'rb') as fh:
            digest = hashlib.sha1(fh.read()).hexdigest()
        marker = os.path.join(folder(), f'.installed_{os.path.basename(zpath)}.sha1')
        if not force and os.path.exists(marker) and open(marker).read().strip() == digest:
            continue
        with zipfile.ZipFile(zpath) as z:
            for name in z.namelist():
                base = os.path.basename(name)
                m = re.fullmatch(r'([A-Z0-9]{3,12})_(1m|5m|15m|30m|1h|4h|1d)\.npz', base)
                if m:
                    import io
                    with np.load(io.BytesIO(z.read(name))) as d:
                        data = {k: d[k] for k in KEYS}
                    n = merge(m.group(1), m.group(2), data)
                    done.append(f'{m.group(1)} {m.group(2)}: {n} candles')
                    if log:
                        log(f'  {base}: {n} candles after merge')
                elif re.fullmatch(r'brain_[A-Z0-9]{3,12}_(1m|5m|15m|30m|1h|4h|1d)\.json', base):
                    tmp = os.path.join(folder(), base + '.tmp')
                    with open(tmp, 'wb') as out:
                        out.write(z.read(name))
                    os.replace(tmp, os.path.join(folder(), base))
                    done.append(base)
        with open(marker, 'w') as fh:
            fh.write(digest)
    return done


def safe_install_packs(**kw):
    """post_migrate hook: never breaks a deploy."""
    try:
        out = install_packs(log=None)
        if out:
            print(f'History packs installed: {len(out)} files')
    except Exception as e:
        logger.warning(f'history pack install failed: {e}')


def as_candles(data, start=None, end=None):
    m = np.ones(len(data['t']), dtype=bool)
    if start is not None:
        m &= data['t'] >= start
    if end is not None:
        m &= data['t'] < end
    return [{'time': int(t), 'open': o, 'high': h, 'low': l, 'close': c, 'volume': v}
            for t, o, h, l, c, v in zip(*(data[k][m] for k in KEYS))]


def coverage():
    out = []
    for name in sorted(os.listdir(folder())):
        if not name.endswith('.npz') or '.tmp' in name:
            continue
        sym, tf = name[:-4].rsplit('_', 1)
        d = load(sym, tf)
        if d is None or not len(d['t']):
            continue
        out.append({'symbol': sym, 'tf': tf, 'bars': int(len(d['t'])),
                    'from': datetime.fromtimestamp(int(d['t'][0]), dt_tz.utc).strftime('%Y-%m-%d'),
                    'to': datetime.fromtimestamp(int(d['t'][-1]), dt_tz.utc).strftime('%Y-%m-%d %H:%M'),
                    'years': round((int(d['t'][-1]) - int(d['t'][0])) / 31557600, 1),
                    'volume': bool(np.mean(d['v'] > 0) > 0.8),
                    'kb': os.path.getsize(path_for(sym, tf)) // 1024})
    return out


# ═══════════════════════════════════════════════════════════════
# DERIV
# ═══════════════════════════════════════════════════════════════
class _DerivClient:
    def __init__(self):
        from . import price_feed
        self.pf = price_feed
        self.ws = None
        self.req = 0

    def _ws(self):
        if self.ws is None:
            self.ws = self.pf.deriv_connect(timeout=15)
        return self.ws

    def candles(self, dsym, gran, start, end):
        for attempt in range(3):
            try:
                ws = self._ws()
                self.req += 1
                rid = self.req
                ws.send(json.dumps({'ticks_history': dsym, 'style': 'candles', 'granularity': gran,
                                    'start': int(start), 'end': int(end), 'count': CHUNK, 'req_id': rid}))
                deadline = time.time() + 30
                while time.time() < deadline:
                    msg = json.loads(ws.recv())
                    if msg.get('req_id') != rid:
                        continue
                    if msg.get('error'):
                        raise RuntimeError(msg['error'].get('message') or 'Deriv error')
                    return [(int(c['epoch']), float(c['open']), float(c['high']), float(c['low']), float(c['close']), 0.0)
                            for c in msg.get('candles') or []]
                raise TimeoutError('no answer')
            except Exception as e:
                self.close()
                if attempt == 2:
                    raise
                time.sleep(2 * (attempt + 1))
        return []

    def close(self):
        try:
            if self.ws:
                self.ws.close()
        except Exception:
            pass
        self.ws = None


def backfill(symbol, tf, years=5, log=print, client=None):
    """Download `years` of candles from Deriv, oldest first, in 5000-candle pieces; merges into the store."""
    from . import price_feed
    symbol = symbol.upper()
    gran = TF_SEC[tf]
    if gran not in DERIV_GRAN:
        raise ValueError(f'Deriv has no {tf} candles')
    dsym = price_feed.DERIV_CANDLE_MAP.get(symbol)
    if not dsym:
        raise ValueError(f'{symbol} is not on Deriv')
    now = int(time.time())
    start = now - int(years * 365.25 * 86400)
    own = client is None
    client = client or _DerivClient()
    total, cur, empty, buf = 0, start, 0, []
    try:
        while cur < now:
            end = min(cur + gran * CHUNK, now)
            rows = client.candles(dsym, gran, cur, end)
            buf += rows
            empty = 0 if rows else empty + 1
            if len(buf) >= 200000:                         # save in big batches (each save rewrites the file)
                total = merge(symbol, tf, buf)
                buf = []
            if log and (rows or empty == 1):
                log(f'  {symbol} {tf} {datetime.fromtimestamp(cur, dt_tz.utc):%Y-%m-%d}: +{len(rows)}')
            cur = end
            time.sleep(0.25)
    finally:
        if buf:
            total = merge(symbol, tf, buf)
        if own:
            client.close()
    return total


def update(symbol, tf, client=None):
    """New candles since the last stored one (Deriv)."""
    d = load(symbol, tf)
    if d is None or not len(d['t']):
        return 0
    from . import price_feed
    dsym = price_feed.DERIV_CANDLE_MAP.get(symbol.upper())
    gran = TF_SEC.get(tf)
    if not dsym or gran not in DERIV_GRAN:
        return 0
    start, now = int(d['t'][-1]), int(time.time())
    own = client is None
    client = client or _DerivClient()
    added = 0
    try:
        while start < now - gran:
            end = min(start + gran * CHUNK, now)
            rows = client.candles(dsym, gran, start, end)
            if rows:
                merge(symbol, tf, rows)
                added += len(rows)
            start = end
    finally:
        if own:
            client.close()
    return added


def safe_update_all():
    """Background (hourly): keep every stored series current. Never raises."""
    from django.core.cache import cache
    if not cache.add('history:update', 1, 3600):
        return 0
    n, client = 0, None
    try:
        client = _DerivClient()
        for row in coverage():
            try:
                n += update(row['symbol'], row['tf'], client=client)
            except Exception as e:
                logger.info(f"history update {row['symbol']} {row['tf']}: {e}")
    except Exception as e:
        logger.warning(f'history update failed: {e}')
    finally:
        if client:
            client.close()
    return n


# ═══════════════════════════════════════════════════════════════
# CSV IMPORT + RESAMPLE
# ═══════════════════════════════════════════════════════════════
_DT_FORMATS = ('%Y.%m.%d %H:%M', '%Y.%m.%d %H:%M:%S', '%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M', '%Y-%m-%dT%H:%M:%S',
               '%Y-%m-%dT%H:%M:%SZ', '%d.%m.%Y %H:%M:%S.%f', '%d.%m.%Y %H:%M:%S', '%Y%m%d %H%M%S', '%Y%m%d %H:%M:%S',
               '%Y-%m-%d', '%Y.%m.%d', '%d/%m/%Y %H:%M', '%m/%d/%Y %H:%M', '%Y%m%d')


def _to_epoch(text):
    text = text.strip().replace(' GMT+0000', '').replace(' UTC', '')
    if text.replace('.', '', 1).isdigit() and len(text.split('.')[0]) >= 9:     # epoch seconds / ms
        x = float(text)
        return int(x / 1000) if x > 1e11 else int(x)
    for fmt in _DT_FORMATS:
        try:
            return int(datetime.strptime(text, fmt).replace(tzinfo=dt_tz.utc).timestamp())
        except ValueError:
            continue
    raise ValueError(f'unknown date format: {text!r}')


def _parse_row(cells):
    """(t, o, h, l, c, v) from one CSV row. Handles:
       Dukascopy   'Gmt time,Open,High,Low,Close,Volume'           01.01.2010 00:00:00.000,...
       HistData    '20100103 170000;1.4316;1.4320;1.4315;1.4318;0'
       MT4 / MT5   '2010.01.04,00:00,1.4316,...'  (date and time in separate columns, optional tick volume)
       generic     time/epoch,open,high,low,close[,volume]"""
    cells = [x.strip() for x in cells if x.strip() != '']
    if len(cells) >= 6 and ':' in cells[1] and not cells[1].replace('.', '').isdigit():    # date, time split
        t = _to_epoch(f'{cells[0]} {cells[1]}')
        nums = cells[2:]
    else:
        t = _to_epoch(cells[0])
        nums = cells[1:]
    o, h, l, c = (float(x) for x in nums[:4])
    v = float(nums[4]) if len(nums) > 4 else 0.0
    return t, o, h, l, c, v


def _import_stream(fh, symbol, tf, log, tz_offset_hours):
    rows, bad, n = [], 0, 0
    sample = fh.read(4096)
    fh.seek(0)
    delim = ';' if sample.count(';') > sample.count(',') else ('\t' if '\t' in sample else ',')
    for cells in csv.reader(fh, delimiter=delim):
        if not cells:
            continue
        try:
            t, o, h, l, c, v = _parse_row(cells)
        except (ValueError, IndexError):
            bad += 1                                   # header lines, blanks
            continue
        if h <= 0 or l <= 0:
            continue
        rows.append((t - int(tz_offset_hours * 3600), o, h, l, c, v))
        n += 1
        if len(rows) >= 500000:
            merge(symbol, tf, rows)
            if log:
                log(f'  {n} rows …')
            rows = []
    if rows:
        merge(symbol, tf, rows)
    return n, bad


def _candle_files(path):
    """CSV files, .zip downloads (the CSV inside is read) and folders of them (HistData: one zip per year/month).
    HistData's .txt files are gap reports, not candles, so they are skipped."""
    import glob
    if os.path.isdir(path):
        found = []
        for ext in ('csv', 'zip'):
            found += glob.glob(os.path.join(path, '**', f'*.{ext}'), recursive=True)
        # a folder that holds both the zip and its unzipped CSV: read the CSV once
        csv_names = {os.path.basename(f).lower() for f in found if f.lower().endswith('.csv')}
        out = []
        for f in sorted(found):
            if f.lower().endswith('.zip'):
                import zipfile
                try:
                    inner = [m for m in zipfile.ZipFile(f).namelist() if m.lower().endswith('.csv')]
                except zipfile.BadZipFile:
                    continue
                if inner and all(os.path.basename(m).lower() in csv_names for m in inner):
                    continue
            out.append(f)
        return out
    return sorted(glob.glob(path)) or [path]


def import_csv(path, symbol, tf, log=print, tz_offset_hours=0):
    """Import candles from a CSV, a .zip holding CSVs, a folder of them, or a pattern like 'data/*.zip'.
    tz_offset_hours: the files' time zone (HistData: -5, Eastern time without daylight saving)."""
    import io
    import zipfile
    total_rows = total_bad = 0
    files = _candle_files(path)
    if not files or not os.path.exists(files[0]):
        raise FileNotFoundError(f'nothing to import at {path}')
    for f in files:
        if f.lower().endswith('.zip'):
            with zipfile.ZipFile(f) as z:
                for m in z.namelist():
                    if m.lower().endswith('.csv'):
                        with z.open(m) as raw:
                            fh = io.TextIOWrapper(io.BytesIO(raw.read()), encoding='utf-8', errors='ignore', newline='')
                            n, bad = _import_stream(fh, symbol, tf, None, tz_offset_hours)
                        total_rows += n; total_bad += bad
                        if log:
                            log(f'  {os.path.basename(f)} → {os.path.basename(m)}: {n} candles')
        else:
            with open(f, newline='', encoding='utf-8', errors='ignore') as fh:
                n, bad = _import_stream(fh, symbol, tf, log if len(files) == 1 else None, tz_offset_hours)
            total_rows += n; total_bad += bad
            if log:
                log(f'  {os.path.basename(f)}: {n} candles')
    d = load(symbol, tf)
    total = len(d['t']) if d else 0
    if log:
        log(f'{symbol} {tf}: {total} candles stored ({total_rows} read from {len(files)} file(s), {total_bad} lines skipped)')
    return total


def resample(symbol, src_tf, dst_tf):
    """Build dst_tf candles from src_tf (e.g. 1m → 15m). Daily candles close at 00:00 UTC."""
    d = load(symbol, src_tf)
    if d is None:
        raise ValueError(f'no {symbol} {src_tf} history')
    step = TF_SEC[dst_tf]
    b = d['t'] // step * step
    starts = np.r_[0, np.flatnonzero(b[1:] != b[:-1]) + 1]
    ends = np.r_[starts[1:], len(b)]
    out = {'t': b[starts], 'o': d['o'][starts], 'c': d['c'][ends - 1],
           'h': np.maximum.reduceat(d['h'], starts), 'l': np.minimum.reduceat(d['l'], starts),
           'v': np.add.reduceat(d['v'], starts)}
    return save(symbol, dst_tf, out)
