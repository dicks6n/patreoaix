# store/pawapay.py
"""
pawaPay Merchant API v2: the M-Pesa PIN prompt (a "deposit" in pawaPay terms).

  POST {base}/v2/deposits            start it  -> status ACCEPTED | REJECTED | DUPLICATE_IGNORED
  GET  {base}/v2/deposits/{id}       its state -> data.status ACCEPTED | PROCESSING | IN_RECONCILIATION | COMPLETED | FAILED

Used for scan packs (transaction_type SCAN_<n>) and wallet deposits (DEPOSIT); begin() starts one, settle() applies it.
The callback pawaPay posts to /api/pawapay/callback/ is only a hint: we never trust its body, we ask pawaPay
for the deposit with our own token (settle()) and act on that answer. The same settle() runs when the page
polls, so a payment still lands if the callback never arrives.

Rules from the docs for M-Pesa Kenya (MPESA_KEN): currency KES, whole shillings only, phone as 2547XXXXXXXX
(digits, country code, no +), depositId a UUIDv4 we store before calling, customerMessage 4-22 letters/digits/spaces.
"""
import logging
import re
import uuid
from decimal import Decimal

import requests
from django.conf import settings

logger = logging.getLogger(__name__)

BASES = {'sandbox': 'https://api.sandbox.pawapay.io', 'live': 'https://api.pawapay.io'}
FINAL = {'COMPLETED', 'FAILED'}

# failureCode -> what we tell the customer
REASONS = {
    'PAYMENT_NOT_APPROVED': 'The M-Pesa prompt was cancelled or timed out.',
    'INSUFFICIENT_BALANCE': 'Not enough money in this M-Pesa account.',
    'PAYER_LIMIT_REACHED': 'This M-Pesa account has reached its limit.',
    'PAYER_NOT_FOUND': 'That number is not registered for M-Pesa.',
    'TRANSACTION_ALREADY_IN_PROCESS': 'Another M-Pesa payment is waiting on this phone. Finish it and try again.',
    'INVALID_PHONE_NUMBER': 'Enter your M-Pesa number, like 0712 345 678.',
    'AMOUNT_OUT_OF_BOUNDS': 'This amount is outside the M-Pesa limits.',
    'PROVIDER_TEMPORARILY_UNAVAILABLE': 'M-Pesa is not answering right now. Try again in a few minutes.',
}


class PawaPayError(Exception):
    pass


TAG = 'PAWAPAY'          # MpesaPayment.merchant_request_id = "PAWAPAY:<KES>" marks a pawaPay payment


def on():
    return bool(getattr(settings, 'PAWAPAY_API_TOKEN', ''))


def wallet_deposits_on():
    """M-Pesa wallet deposits: through pawaPay when its token is set, else Daraja only if MPESA_DEPOSITS_ENABLED."""
    return on() or bool(getattr(settings, 'MPESA_DEPOSITS_ENABLED', False))


def is_pawapay(mp):
    return bool(mp and str(mp.merchant_request_id or '').startswith(TAG))


def base():
    return BASES.get(getattr(settings, 'PAWAPAY_ENV', 'sandbox'), BASES['sandbox'])


def _headers():
    return {'Authorization': f"Bearer {settings.PAWAPAY_API_TOKEN}", 'Content-Type': 'application/json'}


def reason(failure):
    failure = failure or {}
    return REASONS.get(failure.get('failureCode'), 'The M-Pesa payment did not go through.')


def new_id():
    return str(uuid.uuid4())


def message(text):
    """customerMessage: 4-22 chars, letters, digits and spaces only."""
    m = re.sub(r'[^A-Za-z0-9 ]', '', text or '')[:22].strip()
    return m if len(m) >= 4 else 'PATREOAIX'


def start(deposit_id, msisdn, kes, text='PATREOAIX', ref=''):
    """Send the PIN prompt. Returns pawaPay's answer; raises PawaPayError if it was not accepted."""
    body = {
        'depositId': deposit_id,
        'amount': str(int(Decimal(kes))),                     # M-Pesa Kenya deposits take no decimals
        'currency': 'KES',
        'payer': {'type': 'MMO', 'accountDetails': {'phoneNumber': msisdn,
                                                    'provider': getattr(settings, 'PAWAPAY_PROVIDER', 'MPESA_KEN')}},
        'customerMessage': message(text),
    }
    if ref:
        body['clientReferenceId'] = ref
    try:
        r = requests.post(f'{base()}/v2/deposits', json=body, headers=_headers(), timeout=20)
        data = r.json()
    except Exception as e:
        logger.warning(f'pawaPay deposit {deposit_id} failed to start: {e}')
        raise PawaPayError('M-Pesa did not answer. Try again in a minute.')
    st = data.get('status')
    if r.status_code == 200 and st in ('ACCEPTED', 'DUPLICATE_IGNORED'):
        return data
    logger.warning(f'pawaPay deposit {deposit_id} not accepted: HTTP {r.status_code} {data}')
    raise PawaPayError(reason(data.get('failureReason')))


def fetch(deposit_id):
    """The deposit as pawaPay has it ({'status': 'COMPLETED', 'amount': '200', ...}) or None."""
    try:
        r = requests.get(f'{base()}/v2/deposits/{deposit_id}', headers=_headers(), timeout=15)
        data = r.json()
    except Exception as e:
        logger.warning(f'pawaPay status check for {deposit_id} failed: {e}')
        return None
    if r.status_code != 200 or data.get('status') != 'FOUND':
        return None
    return data.get('data') or None


def begin(user, amount_usd, kes, msisdn, transaction_type, text, ref):
    """Store the payment (depositId first, as the docs ask), then send the PIN prompt. → depositId.
    Raises PawaPayError with a customer-facing reason; the stored payment is then marked REJECTED."""
    from django.db import transaction
    from .models import PaymentRequest, MpesaPayment
    dep = new_id()
    with transaction.atomic():
        req = PaymentRequest.objects.create(user=user, amount=amount_usd, transaction_type=transaction_type,
                                            payment_method='M-Pesa', status='PROCESSING')
        mp = MpesaPayment.objects.create(payment_request=req, merchant_request_id=f"{TAG}:{int(kes)}",
                                         checkout_request_id=dep, amount=amount_usd, phone_number=msisdn)
    try:
        start(dep, msisdn, kes, text=text, ref=ref)
    except PawaPayError as e:
        req.status = 'REJECTED'; req.save(update_fields=['status'])
        mp.result_desc = str(e); mp.save(update_fields=['result_desc'])
        raise
    return dep


def _paid(req, receipt):
    """What a confirmed payment buys: scans for SCAN_<n>, wallet money for DEPOSIT."""
    from . import scan_pay
    if scan_pay.is_scan_payment(req):
        scan_pay.paid_by_mpesa(req, receipt)
    elif req.transaction_type == 'DEPOSIT':
        from .models import Transaction
        # its post_save signals credit the wallet, add the first-deposit bonus and notify the customer
        Transaction.objects.create(user=req.user, amount=req.amount, transaction_type='DEPOSIT',
                                   details=f"M-Pesa deposit - Receipt: {receipt or 'pending'}")
    else:
        logger.error(f'pawaPay payment {req.pk} of type {req.transaction_type} confirmed but nothing handles it')


def settle(deposit_id):
    """Ask pawaPay for the deposit and act on ITS answer (never on a callback body). Safe to call any number of
    times: the payment is applied once. → 'completed' | 'failed' | 'pending' | None (not a pawaPay payment)."""
    from django.db import transaction
    from .models import MpesaPayment
    mp = MpesaPayment.objects.filter(checkout_request_id=deposit_id).select_related('payment_request').first()
    if not mp or not is_pawapay(mp) or not mp.payment_request:
        return None
    if mp.payment_request.status == 'APPROVED':
        return 'completed'
    if mp.payment_request.status == 'REJECTED':
        return 'failed'
    d = fetch(deposit_id)
    st = (d or {}).get('status')
    if st not in FINAL:
        return 'pending'
    want = str(mp.merchant_request_id).split(':', 1)[-1]
    with transaction.atomic():
        mp = MpesaPayment.objects.select_for_update().select_related('payment_request').get(pk=mp.pk)
        req = mp.payment_request
        if req.status in ('APPROVED', 'REJECTED'):                       # another request got here first
            return 'completed' if req.status == 'APPROVED' else 'failed'
        ok = (st == 'COMPLETED' and d.get('currency') == 'KES'
              and str(d.get('amount', '')).split('.')[0] == want)
        if st == 'COMPLETED' and not ok:
            logger.error(f"pawaPay deposit {deposit_id} COMPLETED with {d.get('amount')} {d.get('currency')}, "
                         f"expected {want} KES: not credited")
        receipt = str(d.get('providerTransactionId') or '')
        mp.result_code = 0 if ok else 1
        mp.result_desc = 'Completed' if ok else reason(d.get('failureReason'))
        mp.mpesa_receipt_number = receipt
        mp.save()
        req.status = 'APPROVED' if ok else 'REJECTED'
        req.processed = True
        req.save()
        if ok:
            _paid(req, receipt)
    return 'completed' if ok else 'failed'
