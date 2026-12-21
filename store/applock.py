"""Screen lock ("app lock") for signed-in accounts.

After a few minutes away the site asks for the account's PIN, Face ID / fingerprint
(a WebAuthn passkey on that device) or the password before it shows anything again,
the way a banking app does. Nobody is signed out by the lock itself; five wrong
tries in a row sign the session out.

How "away" is measured
  * Server: every page navigation stamps session['pxl_seen']. A navigation that
    arrives more than `minutes` after the last stamp locks the session.
  * Any request (page or data call) arriving more than `minutes` after the last
    stamp locks too, so a page an iPhone wakes up without reloading locks itself
    on its first data call.
  * Browser (partials/app_lock_js.html): watches taps / keys, pings /lock/ping/
    (at most once a minute) while the person is active, notices the app being
    suspended (a jump in the clock) and covers the page while it is in the
    background, then opens /lock/ when it was away too long.
  While locked, pages redirect to /lock/ and API calls get HTTP 423.
"""
import json
import time

from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.hashers import check_password, make_password
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .models import AppLock, Passkey

DEFAULT_MINUTES = 5
MAX_FAILS = 5
EXEMPT_PREFIXES = ('/lock/', '/logout/', '/accounts/logout/', '/static/', '/media/', '/favicon',
                   '/sw.js', '/manifest', '/robots.txt', '/llms.txt', '/webhooks/', '/paystack/webhook', '/mpesa/callback')


def _lock_of(user):
    try:
        return user.app_lock
    except AppLock.DoesNotExist:
        return None


def lock_minutes(user):
    lk = _lock_of(user) if user.is_authenticated else None
    return lk.minutes if lk else DEFAULT_MINUTES


def _is_navigation(request):
    mode = request.META.get('HTTP_SEC_FETCH_MODE')
    if mode:
        return mode == 'navigate'
    return (request.method == 'GET' and 'text/html' in request.META.get('HTTP_ACCEPT', '')
            and request.headers.get('x-requested-with') != 'XMLHttpRequest')


def _stamp(request):
    request.session['pxl_seen'] = int(time.time())


def _unlock(request):
    request.session['pxl_locked'] = False
    request.session['pxl_fails'] = 0
    _stamp(request)


class AppLockMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, 'user', None)
        if not user or not user.is_authenticated or request.path.startswith(EXEMPT_PREFIXES):
            return self.get_response(request)
        lk = _lock_of(user)
        mins = lk.minutes if lk else DEFAULT_MINUTES
        request.px_lock_minutes = mins
        # home-screen app: every fresh launch asks for the PIN / Face ID (like a banking app) when the account has
        # one, except right after signing in
        request.px_launch_lock = bool((lk and lk.pin_hash) or user.passkeys.exists()) and \
            time.time() - request.session.get('pxl_login_at', 0) > 120
        nav = _is_navigation(request)
        s = request.session
        if not s.get('pxl_locked'):
            seen = s.get('pxl_seen')
            if seen is None:
                _stamp(request)                       # first request of this sign-in
            elif time.time() - seen > mins * 60:
                # away too long: lock on ANY request, not only page loads. A phone home-screen app (iPhone) wakes
                # the old page up without reloading it; its first data call then gets 423 and shows the lock.
                s['pxl_locked'] = True
            elif nav:
                _stamp(request)
        if s.get('pxl_locked'):
            if nav or request.method == 'GET' and 'text/html' in request.META.get('HTTP_ACCEPT', ''):
                return redirect(f"{reverse('app_lock')}?next={request.get_full_path()}")
            return JsonResponse({'locked': True, 'error': 'Locked. Unlock with your PIN, Face ID or password.',
                                 'unlock_url': reverse('app_lock')}, status=423)
        return self.get_response(request)


def on_login(sender, request, user, **kwargs):
    """A fresh sign-in starts unlocked."""
    if request is not None and hasattr(request, 'session'):
        _unlock(request)
        request.session['pxl_login_at'] = int(time.time())


def _next(request, value):
    if value and url_has_allowed_host_and_scheme(value, allowed_hosts={request.get_host()},
                                                 require_https=request.is_secure()) \
            and not value.startswith('/lock/'):
        return value
    return reverse('dashboard')


# ── lock screen ──────────────────────────────────────────────────────────────

def lock_screen(request):
    if not request.user.is_authenticated:
        return redirect('account_login')
    request.session['pxl_locked'] = True
    lk = _lock_of(request.user)
    name = (request.user.first_name or request.user.username or '').strip()
    return render(request, 'store/app_lock.html', {
        'next': _next(request, request.GET.get('next')),
        'has_pin': bool(lk and lk.pin_hash),
        'pin_len': lk.pin_len if lk and lk.pin_hash else 0,
        'has_passkey': request.user.passkeys.exists(),
        'has_password': request.user.has_usable_password(),
        'display_name': name[:40],
    })


def _fail(request):
    n = request.session.get('pxl_fails', 0) + 1
    request.session['pxl_fails'] = n
    if n >= MAX_FAILS:
        logout(request)
        return JsonResponse({'ok': False, 'logout': True, 'redirect': reverse('account_login'),
                             'error': 'Too many wrong tries. You were signed out; sign in again.'}, status=403)
    left = MAX_FAILS - n
    return JsonResponse({'ok': False, 'left': left,
                         'error': f'Wrong. {left} {"try" if left == 1 else "tries"} left before you are signed out.'}, status=400)


@require_POST
def unlock(request):
    if not request.user.is_authenticated:
        return JsonResponse({'ok': False, 'redirect': reverse('account_login')}, status=401)
    try:
        body = json.loads(request.body or '{}')
    except ValueError:
        body = {}
    method, value = body.get('method'), str(body.get('value') or '')
    if method == 'pin':
        lk = _lock_of(request.user)
        if not (lk and lk.pin_hash):
            return JsonResponse({'ok': False, 'error': 'No PIN is set on this account.'}, status=400)
        if not check_password(value, lk.pin_hash):
            return _fail(request)
    elif method == 'password':
        if not request.user.has_usable_password() or not request.user.check_password(value):
            return _fail(request)
    else:
        return JsonResponse({'ok': False, 'error': 'Unknown unlock method.'}, status=400)
    _unlock(request)
    return JsonResponse({'ok': True, 'next': _next(request, body.get('next'))})


@require_POST
def ping(request):
    """The open page says the person is still here (called at most once a minute)."""
    if not request.user.is_authenticated:
        return JsonResponse({'ok': False}, status=401)
    seen = request.session.get('pxl_seen')
    if seen and time.time() - seen > lock_minutes(request.user) * 60:
        request.session['pxl_locked'] = True              # the tap that woke the app up came after the lock time
    if request.session.get('pxl_locked'):
        return JsonResponse({'ok': False, 'locked': True})
    _stamp(request)
    return JsonResponse({'ok': True, 'minutes': lock_minutes(request.user)})


# ── settings (profile → Security) ────────────────────────────────────────────

def lock_state(user):
    lk = _lock_of(user)
    return {
        'has_pin': bool(lk and lk.pin_hash),
        'minutes': lk.minutes if lk else DEFAULT_MINUTES,
        'choices': AppLock.MINUTE_CHOICES,
        'passkeys': [{'id': p.id, 'name': p.name or 'Face ID / fingerprint',
                      'added': p.created_at.strftime('%d %b %Y'),
                      'used': p.last_used.strftime('%d %b %Y, %H:%M') if p.last_used else ''}
                     for p in user.passkeys.all()],
    }


@login_required
@require_POST
def lock_settings(request):
    try:
        body = json.loads(request.body or '{}')
    except ValueError:
        return JsonResponse({'ok': False, 'error': 'Bad request.'}, status=400)
    lk, _ = AppLock.objects.get_or_create(user=request.user)
    action = body.get('action')
    if action in ('set_pin', 'remove_pin') and lk.pin_hash:
        cur = str(body.get('current') or '')
        ok = check_password(cur, lk.pin_hash) or (request.user.has_usable_password() and request.user.check_password(cur))
        if not ok:
            return JsonResponse({'ok': False, 'error': 'Your current PIN (or password) is wrong.'}, status=400)
    if action == 'set_pin':
        pin = str(body.get('pin') or '')
        if not (pin.isdigit() and 4 <= len(pin) <= 6):
            return JsonResponse({'ok': False, 'error': 'The PIN must be 4 to 6 digits.'}, status=400)
        if len(set(pin)) == 1 or pin in '0123456789' or pin in '9876543210':
            return JsonResponse({'ok': False, 'error': 'That PIN is too easy to guess. Pick another.'}, status=400)
        lk.pin_hash, lk.pin_len = make_password(pin), len(pin)
        lk.save()
        return JsonResponse({'ok': True, 'message': 'PIN saved.', 'state': lock_state(request.user)})
    if action == 'remove_pin':
        lk.pin_hash, lk.pin_len = '', 0
        lk.save()
        return JsonResponse({'ok': True, 'message': 'PIN removed.', 'state': lock_state(request.user)})
    if action == 'minutes':
        try:
            m = int(body.get('minutes'))
        except (TypeError, ValueError):
            m = 0
        if m not in AppLock.MINUTE_CHOICES:
            return JsonResponse({'ok': False, 'error': 'Pick one of the listed times.'}, status=400)
        lk.minutes = m
        lk.save()
        return JsonResponse({'ok': True, 'message': f'Locks after {m} min away.', 'state': lock_state(request.user)})
    if action == 'remove_passkey':
        request.user.passkeys.filter(id=body.get('id')).delete()
        return JsonResponse({'ok': True, 'message': 'Removed.', 'state': lock_state(request.user)})
    return JsonResponse({'ok': False, 'error': 'Unknown action.'}, status=400)


# ── Face ID / fingerprint (WebAuthn passkeys) ────────────────────────────────

def _rp(request):
    host = request.get_host()
    return host.split(':')[0], f'{request.scheme}://{host}'


@login_required
@require_POST
def passkey_register_options(request):
    from webauthn import generate_registration_options, options_to_json
    from webauthn.helpers import base64url_to_bytes
    from webauthn.helpers.structs import (AuthenticatorAttachment, AuthenticatorSelectionCriteria,
                                          PublicKeyCredentialDescriptor, ResidentKeyRequirement,
                                          UserVerificationRequirement)
    rp_id, _ = _rp(request)
    u = request.user
    opts = generate_registration_options(
        rp_id=rp_id, rp_name='PATREOAIX', user_id=str(u.pk).encode(), user_name=u.email or u.username,
        user_display_name=(u.get_full_name() or u.username)[:64],
        authenticator_selection=AuthenticatorSelectionCriteria(
            authenticator_attachment=AuthenticatorAttachment.PLATFORM,
            resident_key=ResidentKeyRequirement.PREFERRED,
            user_verification=UserVerificationRequirement.REQUIRED),
        exclude_credentials=[PublicKeyCredentialDescriptor(id=base64url_to_bytes(p.credential_id)) for p in u.passkeys.all()],
    )
    request.session['pxl_reg_challenge'] = opts.challenge.hex()
    return JsonResponse(json.loads(options_to_json(opts)))


@login_required
@require_POST
def passkey_register_verify(request):
    from webauthn import verify_registration_response
    from webauthn.helpers import bytes_to_base64url
    ch = request.session.pop('pxl_reg_challenge', None)
    if not ch:
        return JsonResponse({'ok': False, 'error': 'Start again.'}, status=400)
    body = json.loads(request.body or '{}')
    rp_id, origin = _rp(request)
    try:
        v = verify_registration_response(credential=body.get('credential'), expected_challenge=bytes.fromhex(ch),
                                         expected_rp_id=rp_id, expected_origin=origin, require_user_verification=True)
    except Exception as e:  # noqa: BLE001 - library raises several types
        return JsonResponse({'ok': False, 'error': f'This device key was not accepted ({e}).'}, status=400)
    Passkey.objects.update_or_create(
        credential_id=bytes_to_base64url(v.credential_id),
        defaults={'user': request.user, 'public_key': v.credential_public_key, 'sign_count': v.sign_count,
                  'name': str(body.get('name') or '')[:80]})
    return JsonResponse({'ok': True, 'message': 'Face ID / fingerprint is on for this device.', 'state': lock_state(request.user)})


@require_POST
def passkey_auth_options(request):
    if not request.user.is_authenticated:
        return JsonResponse({'ok': False}, status=401)
    from webauthn import generate_authentication_options, options_to_json
    from webauthn.helpers import base64url_to_bytes
    from webauthn.helpers.structs import PublicKeyCredentialDescriptor, UserVerificationRequirement
    rp_id, _ = _rp(request)
    opts = generate_authentication_options(
        rp_id=rp_id, user_verification=UserVerificationRequirement.REQUIRED,
        allow_credentials=[PublicKeyCredentialDescriptor(id=base64url_to_bytes(p.credential_id)) for p in request.user.passkeys.all()])
    request.session['pxl_auth_challenge'] = opts.challenge.hex()
    return JsonResponse(json.loads(options_to_json(opts)))


@require_POST
def passkey_auth_verify(request):
    if not request.user.is_authenticated:
        return JsonResponse({'ok': False, 'redirect': reverse('account_login')}, status=401)
    from webauthn import verify_authentication_response
    ch = request.session.pop('pxl_auth_challenge', None)
    body = json.loads(request.body or '{}')
    cred = body.get('credential') or {}
    pk = request.user.passkeys.filter(credential_id=cred.get('id', '')).first()
    if not ch or not pk:
        return JsonResponse({'ok': False, 'error': 'This device key is not on your account. Use your PIN or password.'}, status=400)
    rp_id, origin = _rp(request)
    try:
        v = verify_authentication_response(credential=cred, expected_challenge=bytes.fromhex(ch), expected_rp_id=rp_id,
                                           expected_origin=origin, credential_public_key=bytes(pk.public_key),
                                           credential_current_sign_count=pk.sign_count, require_user_verification=True)
    except Exception:  # noqa: BLE001
        return _fail(request)
    pk.sign_count, pk.last_used = v.new_sign_count, timezone.now()
    pk.save(update_fields=['sign_count', 'last_used'])
    _unlock(request)
    return JsonResponse({'ok': True, 'next': _next(request, body.get('next'))})
