# store/scan_pay.py
"""
Pay per scan: the AI Scanner without a subscription.

  * One scan = the full AI analysis of one market (direction, grade, entry, stop, targets, entry coach).
    It stays open for SCAN_UNLOCK_HOURS (default 4), so refreshing the page or switching style never charges again.
  * Scans come in packs (settings.SCAN_PACKS, "scans:KES,…"), paid with M-Pesa (STK push to the phone)
    or from the wallet balance. Unused scans never expire.
  * Trader, Pro and VIP members (and the free trial) scan without credits; staff too.

M-Pesa: the payment is a PaymentRequest with transaction_type "SCAN_<n>". The PIN prompt goes through pawaPay
when PAWAPAY_API_TOKEN is set (settle_pawapay(), on its callback or when the page polls), else through Daraja
(views.mpesa_callback, after Safaricom confirmed it). Either way paid_by_mpesa() adds scans; nothing reaches the wallet.
"""
import logging
from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP

from django.conf import settings
from django.db import transaction
from django.db.models import F
from django.utils import timezone

logger = logging.getLogger(__name__)


class ScanPayError(Exception):
    pass


def _rate():
    try:
        from .views import _usd_kes_rate
        return Decimal(str(_usd_kes_rate()))
    except Exception:
        return Decimal('130')


def packs(usd=True):
    """[{key, scans, kes, usd, per_scan_kes, save}] from settings.SCAN_PACKS (usd=False skips the FX lookup)."""
    out = []
    raw = getattr(settings, 'SCAN_PACKS', '1:50,5:200,20:600') or '1:50'
    rate = _rate() if usd else Decimal('130')
    for part in str(raw).split(','):
        try:
            n, kes = part.split(':')
            n, kes = int(n), int(kes)
        except ValueError:
            continue
        if n < 1 or kes < 1:
            continue
        usd = (Decimal(kes) / rate).quantize(Decimal('0.01'), ROUND_HALF_UP)
        out.append({'key': str(n), 'scans': n, 'kes': kes, 'usd': usd, 'per_scan_kes': round(kes / n)})
    out.sort(key=lambda p: p['scans'])
    if out:
        base = out[0]['kes'] / out[0]['scans']
        for p in out:
            p['save'] = max(0, round(100 - 100 * p['per_scan_kes'] / base)) if base else 0
    return out


def pack(key):
    return next((p for p in packs() if p['key'] == str(key)), None)


def unlock_hours():
    return max(1, int(getattr(settings, 'SCAN_UNLOCK_HOURS', 4) or 4))


def mpesa_on():
    return bool(getattr(settings, 'MPESA_SCANS_ENABLED', False))


def unlimited(user):
    """Members (Trader and up, trial included) and staff scan without credits."""
    if not user or not user.is_authenticated:
        return False
    if user.is_staff:
        return True
    from .membership import has_rank, SIGNALS_RANK
    return has_rank(user, SIGNALS_RANK)


def credits(user):
    from .models import UserProfile
    row = UserProfile.objects.filter(user=user).values('scan_credits').first()
    return int(row['scan_credits']) if row else 0


def open_unlocks(user):
    from .models import ScanUnlock
    return ScanUnlock.objects.filter(user=user, until__gt=timezone.now()).order_by('-until')


def unlocked(user, symbol):
    return open_unlocks(user).filter(symbol=str(symbol).upper()).exists()


def use(user, symbol):
    """Spend one credit to open `symbol`. → the ScanUnlock, or None when there are no credits left."""
    from .models import UserProfile, ScanUnlock
    symbol = str(symbol).upper()
    with transaction.atomic():
        UserProfile.objects.get_or_create(user=user)
        if UserProfile.objects.filter(user=user, scan_credits__gte=1).update(scan_credits=F('scan_credits') - 1) != 1:
            return None
        return ScanUnlock.objects.create(user=user, symbol=symbol, until=timezone.now() + timedelta(hours=unlock_hours()))


def access(user, symbol, spend=True):
    """→ (allowed, how) with how in 'member' | 'open' | 'credit' | 'pay'."""
    if unlimited(user):
        return True, 'member'
    if unlocked(user, symbol):
        return True, 'open'
    if spend and use(user, symbol):
        return True, 'credit'
    return False, 'pay'


def grant(user, n):
    from .models import UserProfile
    UserProfile.objects.get_or_create(user=user)
    UserProfile.objects.filter(user=user).update(scan_credits=F('scan_credits') + int(n))


def _notify(user, p, how, receipt=''):
    try:
        from .models import Notification
        Notification.objects.create(
            user=user, category='FUNDING', priority='success',
            title=f"{p['scans']} scan{'s' if p['scans'] > 1 else ''} added ✅",
            message=f"Paid KES {p['kes']:,} by {how}{f' (receipt {receipt})' if receipt else ''}. Open the AI Scanner and pick a market.",
            action_url='/scanner/', action_label='Open the scanner')
    except Exception:
        pass


def buy_with_wallet(user, key):
    """Pay a pack from the Exchange (wallet) balance. → the pack."""
    from . import ledger
    from .models import Account, Transaction
    p = pack(key)
    if not p:
        raise ScanPayError('Choose a scan pack.')
    with transaction.atomic():
        wallet, _ = Account.objects.get_or_create(user=user, account_type='EXCHANGE', defaults={'balance': Decimal('0')})
        if not ledger.debit(Account, wallet.pk, p['usd']):
            wallet.refresh_from_db()
            raise ScanPayError(f"Not enough balance: {p['scans']} scan{'s' if p['scans'] > 1 else ''} cost ${p['usd']} "
                               f"and your wallet has ${wallet.balance:.2f}. Pay with M-Pesa instead, or deposit first.")
        Transaction.objects.create(user=user, amount=p['usd'], transaction_type='SCAN_PURCHASE',
                                   details=f"{p['scans']} AI scan{'s' if p['scans'] > 1 else ''} · KES {p['kes']:,} · wallet")
        grant(user, p['scans'])
    _notify(user, p, 'wallet')
    return p


def start_mpesa(user, key, phone):
    """Send the STK push for a pack. → {'checkout_id', 'kes'}."""
    from .models import PaymentRequest, MpesaPayment
    if not mpesa_on():
        raise ScanPayError('M-Pesa is not available right now. Pay from your wallet balance instead.')
    p = pack(key)
    if not p:
        raise ScanPayError('Choose a scan pack.')
    from .views import format_mpesa_number
    msisdn = format_mpesa_number(phone or '')
    if not (msisdn.isdigit() and len(msisdn) == 12 and msisdn.startswith('254')):
        raise ScanPayError('Enter your M-Pesa number, like 0712 345 678.')
    from . import pawapay
    if pawapay.on():
        return _start_pawapay(user, p, msisdn)
    from django_daraja.mpesa.core import MpesaClient
    try:
        r = MpesaClient().stk_push(phone_number=msisdn, amount=int(p['kes']), account_reference=f"SCAN-{user.id}",
                                   transaction_desc=f"{p['scans']} AI scans", callback_url=settings.MPESA_CALLBACK_URL)
    except Exception as e:
        logger.warning(f'Scan STK push failed for {user.pk}: {e}')
        raise ScanPayError('M-Pesa did not answer. Try again in a minute.')
    if str(getattr(r, 'response_code', '')) != '0':
        raise ScanPayError(f"M-Pesa: {getattr(r, 'response_description', None) or 'the request was refused'}")
    with transaction.atomic():
        req = PaymentRequest.objects.create(user=user, amount=p['usd'], transaction_type=f"SCAN_{p['scans']}",
                                            payment_method='M-Pesa', status='PROCESSING')
        MpesaPayment.objects.create(payment_request=req, merchant_request_id=r.merchant_request_id,
                                    checkout_request_id=r.checkout_request_id, amount=p['usd'], phone_number=msisdn)
    return {'checkout_id': r.checkout_request_id, 'kes': p['kes']}


PAWA_TAG = 'PAWAPAY'


def _start_pawapay(user, p, msisdn):
    """pawaPay: store the depositId first (as its docs ask), then send the PIN prompt."""
    from .models import PaymentRequest, MpesaPayment
    from . import pawapay
    dep = pawapay.new_id()
    with transaction.atomic():
        req = PaymentRequest.objects.create(user=user, amount=p['usd'], transaction_type=f"SCAN_{p['scans']}",
                                            payment_method='M-Pesa', status='PROCESSING')
        mp = MpesaPayment.objects.create(payment_request=req, merchant_request_id=f"{PAWA_TAG}:{int(p['kes'])}",
                                         checkout_request_id=dep, amount=p['usd'], phone_number=msisdn)
    try:
        pawapay.start(dep, msisdn, p['kes'], text=f"{p['scans']} AI scans", ref=f"SCAN-{user.id}")
    except pawapay.PawaPayError as e:
        req.status = 'REJECTED'; req.save(update_fields=['status'])
        mp.result_desc = str(e); mp.save(update_fields=['result_desc'])
        raise ScanPayError(str(e))
    return {'checkout_id': dep, 'kes': p['kes']}


def is_pawapay(mp):
    return bool(mp and str(mp.merchant_request_id or '').startswith(PAWA_TAG))


def settle_pawapay(deposit_id):
    """Ask pawaPay for the deposit and act on ITS answer (never on a callback body). Safe to call any number of
    times: scans are added once. Returns 'completed' | 'failed' | 'pending' | None (unknown deposit)."""
    from .models import MpesaPayment
    from . import pawapay
    mp = MpesaPayment.objects.filter(checkout_request_id=deposit_id).select_related('payment_request').first()
    if not mp or not is_pawapay(mp) or not mp.payment_request:
        return None
    if mp.payment_request.status == 'APPROVED':
        return 'completed'
    if mp.payment_request.status == 'REJECTED':
        return 'failed'
    d = pawapay.fetch(deposit_id)
    st = (d or {}).get('status')
    if st not in pawapay.FINAL:
        return 'pending'
    want = str(mp.merchant_request_id).split(':', 1)[-1]
    with transaction.atomic():
        mp = MpesaPayment.objects.select_for_update().select_related('payment_request').get(pk=mp.pk)
        req = mp.payment_request
        if req.status in ('APPROVED', 'REJECTED'):                      # another request got here first
            return 'completed' if req.status == 'APPROVED' else 'failed'
        ok = (st == 'COMPLETED' and d.get('currency') == 'KES'
              and str(d.get('amount', '')).split('.')[0] == want)
        if st == 'COMPLETED' and not ok:
            logger.error(f'pawaPay deposit {deposit_id} COMPLETED with {d.get("amount")} {d.get("currency")}, '
                         f'expected {want} KES: not credited')
        receipt = str(d.get('providerTransactionId') or '')
        mp.result_code = 0 if ok else 1
        mp.result_desc = 'Completed' if ok else pawapay.reason(d.get('failureReason'))
        mp.mpesa_receipt_number = receipt
        mp.save()
        req.status = 'APPROVED' if ok else 'REJECTED'
        req.processed = True
        req.save()
        if ok:
            paid_by_mpesa(req, receipt)
    return 'completed' if ok else 'failed'


def is_scan_payment(payment_req):
    return bool(payment_req and str(payment_req.transaction_type or '').startswith('SCAN_'))


def paid_by_mpesa(payment_req, receipt=''):
    """Called by views.mpesa_callback inside its transaction, after Safaricom confirmed the payment."""
    from .models import Transaction
    try:
        n = int(str(payment_req.transaction_type).split('_', 1)[1])
    except (IndexError, ValueError):
        n = 1
    p = next((x for x in packs() if x['scans'] == n), None) or {'scans': n, 'kes': int(payment_req.amount * _rate())}
    grant(payment_req.user, n)
    Transaction.objects.create(user=payment_req.user, amount=payment_req.amount, transaction_type='SCAN_PURCHASE',
                               details=f"{n} AI scan{'s' if n > 1 else ''} · M-Pesa {receipt or ''}".strip())
    _notify(payment_req.user, p, 'M-Pesa', receipt)


def status(user):
    from .models import Account
    wallet = Account.objects.filter(user=user, account_type='EXCHANGE').values_list('balance', flat=True).first() or 0
    return {
        'wallet': f'{wallet:.2f}',
        'unlimited': unlimited(user), 'credits': credits(user), 'hours': unlock_hours(), 'mpesa': mpesa_on(),
        'open': [{'symbol': u.symbol, 'until': u.until.isoformat()} for u in open_unlocks(user)[:30]],
    }
