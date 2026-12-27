# store/pawapay.py
"""
pawaPay Merchant API v2: the M-Pesa PIN prompt (a "deposit" in pawaPay terms).

  POST {base}/v2/deposits            start it  -> status ACCEPTED | REJECTED | DUPLICATE_IGNORED
  GET  {base}/v2/deposits/{id}       its state -> data.status ACCEPTED | PROCESSING | IN_RECONCILIATION | COMPLETED | FAILED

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


def on():
    return bool(getattr(settings, 'PAWAPAY_API_TOKEN', ''))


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
