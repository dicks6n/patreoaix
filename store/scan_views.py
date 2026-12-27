# store/scan_views.py
"""The AI Scanner side: /scanner/ and its API (pay per scan, store/scan_pay.py)."""
import json
import logging
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET, require_POST

from . import scan_pay

logger = logging.getLogger(__name__)


def _body(request):
    if request.content_type == 'application/json':
        try:
            return json.loads(request.body.decode('utf-8') or '{}')
        except ValueError:
            return {}
    return request.POST


def _markets():
    from . import chart_scanner as cs, mt5_service as mt5
    out = []
    for s in cs.SCAN_SYMBOLS:
        spec = mt5.SPECS.get(s)
        out.append({'symbol': s, 'name': getattr(spec, 'description', s) if spec else s,
                    'kind': getattr(spec, 'kind', 'other') if spec else 'other'})
    return out


@login_required
def scanner_page(request):
    from . import chart_scanner as cs
    from .models import Account
    wallet = Account.objects.filter(user=request.user, account_type='EXCHANGE').values_list('balance', flat=True).first() or 0
    st = scan_pay.status(request.user)
    return render(request, 'store/scanner.html', {
        'scan': st, 'packs': scan_pay.packs(), 'markets': _markets(), 'styles': list(cs.STYLES.keys()),
        'wallet_balance': wallet, 'scan_json': st,
    })


@login_required
@require_GET
def api_status(request):
    return JsonResponse({'success': True, **scan_pay.status(request.user)})


@login_required
@require_POST
def api_run(request):
    """Run one scan. Members and open markets are free; otherwise one credit; no credits → 402 with the packs."""
    from . import chart_scanner as cs
    b = _body(request)
    symbol = str(b.get('symbol') or '').upper()
    style = b.get('style') if b.get('style') in cs.STYLES else 'intraday'
    if symbol not in cs.SCAN_SYMBOLS:
        return JsonResponse({'success': False, 'error': 'Pick a market from the list.'}, status=400)
    ok, how = scan_pay.access(request.user, symbol, spend=True)
    if not ok:
        return JsonResponse({'success': False, 'pay': True, 'error': 'You have no scans left. Buy a pack to scan this market.',
                             **scan_pay.status(request.user)}, status=402)
    try:
        res = cs.analyse(symbol, style, detail=True)
    except Exception as e:
        logger.exception(f'Scanner run failed for {symbol}: {e}')
        res = {'ok': False, 'error': 'The scan failed. Try again in a moment.'}
    res = {k: v for k, v in (res or {}).items() if k != 'charts'}
    if not res.get('ok') and how == 'credit':          # a failed scan gives the credit back
        from .models import ScanUnlock
        last = ScanUnlock.objects.filter(user=request.user, symbol=symbol).order_by('-created_at').first()
        if last:
            last.delete()
        scan_pay.grant(request.user, 1)
        how = 'refunded'
    return JsonResponse({'success': bool(res.get('ok')), 'how': how, 'result': res, 'error': res.get('error'),
                         **scan_pay.status(request.user)})


@login_required
@require_POST
def api_buy(request):
    b = _body(request)
    key, method = str(b.get('pack') or ''), str(b.get('method') or 'mpesa').lower()
    try:
        if method == 'wallet':
            p = scan_pay.buy_with_wallet(request.user, key)
            return JsonResponse({'success': True, 'done': True,
                                 'message': f"{p['scans']} scan{'s' if p['scans'] > 1 else ''} added.", **scan_pay.status(request.user)})
        r = scan_pay.start_mpesa(request.user, key, b.get('phone'))
        return JsonResponse({'success': True, 'done': False, 'checkout_id': r['checkout_id'],
                             'message': f"Check your phone and enter your M-Pesa PIN to pay KES {r['kes']:,}."})
    except scan_pay.ScanPayError as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


def open_scan_or_members(view):
    """For per-market AI endpoints: members, or a market this user opened with a paid scan."""
    from .membership import members_only_response

    @wraps(view)
    def wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            from django.contrib.auth.views import redirect_to_login
            return redirect_to_login(request.get_full_path())
        sym = kwargs.get('symbol') or ''
        if scan_pay.unlimited(request.user) or (sym and scan_pay.unlocked(request.user, sym)):
            return view(request, *args, **kwargs)
        return members_only_response(request)
    return wrapped
