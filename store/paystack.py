# store/paystack.py
"""
Card payments through Paystack (Visa / Mastercard, plus Apple Pay where Paystack offers it).

Card details never touch this server: the client pays on Paystack's checkout page, then
  • comes back to /payments/paystack/callback/?reference=…   and
  • Paystack also calls /payments/paystack/webhook/ (signed with the secret key).
Both ask Paystack's API to verify the transaction before anything is credited, and each payment is applied once
(PaymentRequest.processed, row locked).

What a card can pay for
  • a subscription plan (Academy / Trader / Pro / VIP): activates it for 30 days, like the wallet-balance path
  • a wallet deposit: credits the Exchange (wallet) account, like a USDT deposit

Setup (.env):
    PAYSTACK_SECRET_KEY=sk_live_…      PAYSTACK_PUBLIC_KEY=pk_live_…
    PAYSTACK_CURRENCY=KES              (Kenyan merchants settle in KES; USD if Paystack enabled it for you)
    PAYSTACK_USD_RATE=130              KES per USD for the charge (prices on the site are in USD)
    PAYSTACK_DEPOSITS=True             card deposits to the wallet (False = subscriptions only)
    PAYSTACK_MIN_DEPOSIT=10  PAYSTACK_MAX_DEPOSIT=2000   (USD)
Paystack dashboard → Settings → API Keys & Webhooks: Webhook URL  https://www.patreoaix.com/payments/paystack/webhook/
                                                    Callback URL https://www.patreoaix.com/payments/paystack/callback/
"""
import hashlib
import hmac
import logging
import secrets
from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP

from django.conf import settings
from django.db import transaction
from django.utils import timezone

logger = logging.getLogger(__name__)

API = 'https://api.paystack.co'


class PaystackError(Exception):
    pass


def _cfg(name, default=''):
    import os
    return str(getattr(settings, name, '') or os.getenv(name, '') or default)


def configured():
    return bool(_cfg('PAYSTACK_SECRET_KEY'))


def deposits_on():
    # Card deposits stay off (the deposit page shows "Coming soon") until CARD_DEPOSITS_ENABLED=True in .env.
    # The Paystack code, the route and the webhook are all ready; only this switch hides them.
    return (_cfg('CARD_DEPOSITS_ENABLED', 'False') == 'True' and configured()
            and _cfg('PAYSTACK_DEPOSITS', 'True') == 'True')


def currency():
    return _cfg('PAYSTACK_CURRENCY', 'KES').upper()


def limits():
    return Decimal(_cfg('PAYSTACK_MIN_DEPOSIT', '10')), Decimal(_cfg('PAYSTACK_MAX_DEPOSIT', '2000'))


def charge_amount(usd):
    """(amount in the charge currency, in sub-units for Paystack). USD prices convert at PAYSTACK_USD_RATE."""
    usd = Decimal(str(usd))
    if currency() == 'USD':
        major = usd
    else:
        major = (usd * Decimal(_cfg('PAYSTACK_USD_RATE', '130'))).quantize(Decimal('1'), rounding=ROUND_HALF_UP)
    return major, int((major * 100).to_integral_value())


def _request(method, path, **kw):
    import requests
    r = requests.request(method, API + path, timeout=30,
                         headers={'Authorization': f"Bearer {_cfg('PAYSTACK_SECRET_KEY')}", 'Content-Type': 'application/json'}, **kw)
    try:
        body = r.json()
    except ValueError:
        raise PaystackError(f'Paystack HTTP {r.status_code}')
    if not body.get('status'):
        raise PaystackError(body.get('message') or f'Paystack HTTP {r.status_code}')
    return body.get('data') or {}


# ═══════════════════════════════════════════════════════════════
# START A PAYMENT
# ═══════════════════════════════════════════════════════════════
def start(request, kind, amount_usd, tier=''):
    """Create the PaymentRequest and the Paystack checkout. Returns the URL to send the client to."""
    from .models import PaymentRequest
    if not configured():
        raise PaystackError('Card payments are not set up yet.')
    user = request.user
    if not user.email:
        raise PaystackError('Add an email address to your profile first: the card receipt is sent there.')
    amount_usd = Decimal(str(amount_usd)).quantize(Decimal('0.01'))
    if kind == 'deposit':
        lo, hi = limits()
        if not deposits_on():
            raise PaystackError('Card deposits are not available.')
        if not (lo <= amount_usd <= hi):
            raise PaystackError(f'Card deposits are ${lo:.0f} to ${hi:.0f}.')
        ttype = 'DEPOSIT'
    else:
        ttype = f'SUB_{tier.upper()}'
    reference = f"PX-{'SUB' if kind != 'deposit' else 'DEP'}-{user.id}-{secrets.token_hex(6)}"
    major, minor = charge_amount(amount_usd)
    pr = PaymentRequest.objects.create(user=user, amount=amount_usd, transaction_type=ttype, payment_method='Card',
                                       provider_reference=reference, status='PENDING')
    callback = request.build_absolute_uri('/payments/paystack/callback/')
    try:
        data = _request('POST', '/transaction/initialize', json={
            'email': user.email, 'amount': minor, 'currency': currency(), 'reference': reference,
            'callback_url': callback, 'channels': [c.strip() for c in _cfg('PAYSTACK_CHANNELS', 'card').split(',') if c.strip()],
            'metadata': {'user_id': user.id, 'kind': kind, 'tier': tier, 'usd': str(amount_usd),
                         'custom_fields': [{'display_name': 'Account', 'variable_name': 'account', 'value': user.username}]},
        })
    except Exception as e:
        PaymentRequest.objects.filter(pk=pr.pk).update(status='REJECTED')
        raise PaystackError(f'Could not open the card checkout: {e}')
    return data['authorization_url']


# ═══════════════════════════════════════════════════════════════
# CONFIRM (callback + webhook)
# ═══════════════════════════════════════════════════════════════
def verify(reference):
    """Ask Paystack about the transaction; apply it once if it succeeded. Returns (PaymentRequest|None, status)."""
    from .models import PaymentRequest
    pr = PaymentRequest.objects.filter(provider_reference=reference, payment_method='Card').first()
    if pr is None:
        return None, 'unknown'
    if pr.processed:
        return pr, 'already'
    data = _request('GET', f'/transaction/verify/{reference}')
    status = data.get('status')
    if status != 'success':
        if status in ('failed', 'abandoned', 'reversed'):
            PaymentRequest.objects.filter(pk=pr.pk, processed=False).update(status='REJECTED')
        return pr, status or 'pending'
    _, expected = charge_amount(pr.amount)
    if int(data.get('amount') or 0) < expected or str(data.get('currency', '')).upper() != currency() \
            or data.get('reference') != reference:
        logger.error(f'Paystack {reference}: amount/currency mismatch {data.get("amount")} {data.get("currency")} vs {expected} {currency()}')
        PaymentRequest.objects.filter(pk=pr.pk, processed=False).update(status='REJECTED', admin_notes='Amount or currency did not match')
        return pr, 'mismatch'
    return _apply(pr.pk, data), 'success'


def _apply(pr_id, data):
    from .models import PaymentRequest, Transaction, UserProfile, FundedAccount, Notification
    with transaction.atomic():
        pr = PaymentRequest.objects.select_for_update().get(pk=pr_id)
        if pr.processed:
            return pr
        card = data.get('authorization') or {}
        card_txt = f"{(card.get('brand') or 'card').title()} •••• {card.get('last4') or '????'}"
        is_sub = pr.transaction_type.startswith('SUB_')
        if is_sub:
            from .views import TIER_CONFIG, credit_referrer_on_subscription
            tier = pr.transaction_type.split('_', 1)[1].lower()
            now = timezone.now()
            p, _ = UserProfile.objects.get_or_create(user=pr.user)
            p.subscription_tier, p.is_active_subscription = tier, True
            p.subscription_started_at = now
            p.subscription_expires_at = now + timedelta(days=30)
            p.last_renewal_amount = pr.amount
            p.save()
            funded = TIER_CONFIG.get(tier, {}).get('funded_amount') or 0
            if funded > 0:
                fa, _ = FundedAccount.objects.get_or_create(user=pr.user)
                fa.initial_balance = fa.balance = funded
                fa.is_funded = True
                fa.save()
            Transaction.objects.create(user=pr.user, amount=pr.amount, transaction_type='SUBSCRIPTION',
                                       details=f"Subscribed to {tier.upper()} by card ({card_txt}) · ref {pr.provider_reference}")
        else:
            # the Transaction post_save signal credits the Exchange (wallet) balance, as for USDT deposits
            Transaction.objects.create(user=pr.user, amount=pr.amount, transaction_type='DEPOSIT',
                                       details=f"Card deposit ({card_txt}) · ref {pr.provider_reference}")
        pr.status, pr.processed = 'APPROVED', True
        pr.admin_notes = f"Paystack {data.get('id')} · {data.get('amount')} {data.get('currency')} · {card_txt}"
        pr.save(update_fields=['status', 'processed', 'admin_notes'])
    if is_sub:
        try:
            credit_referrer_on_subscription(pr.user, pr.amount, tier.upper())
        except Exception as e:
            logger.warning(f'referral credit after card subscription: {e}')
    try:
        Notification.objects.create(
            user=pr.user, category='FUNDING', priority='success',
            title=f"Card payment received ✅ ${pr.amount:.2f}",
            message=(f"Your {card_txt} payment of ${pr.amount:.2f} went through. "
                     + (f"Your {tier.upper()} plan is active for 30 days." if is_sub else "It is in your wallet now.")),
            action_url='/subscription/' if is_sub else '/wallet/', action_label='View plan' if is_sub else 'View wallet')
    except Exception:
        pass
    return pr


def valid_signature(raw_body, signature):
    secret = _cfg('PAYSTACK_SECRET_KEY').encode()
    if not secret or not signature:
        return False
    return hmac.compare_digest(hmac.new(secret, raw_body, hashlib.sha512).hexdigest(), signature)
