"""Site-wide security: things every request passes through.

* LoginThrottleMiddleware – stops password / code guessing: limits sign-in, sign-up, one-time-code,
  password and API-token attempts per IP address and per account (wrong passwords lock that account's
  sign-in for 15 minutes after 8 misses).
* OriginGuardMiddleware   – a second wall against cross-site requests: a POST / PUT / PATCH / DELETE sent
  by a page on another website is refused, also for the views that skip Django's CSRF check (payment
  webhooks come from servers and carry no Origin, so they still work).
* SecurityHeadersMiddleware – browser hardening headers (no camera / mic / location by default, no
  embedding by other sites, isolation from other windows, strict HTTPS).
* private_storage – ID documents, selfies and payment proofs live outside the public media folder and
  are only served through views that check who is asking (staff, or the two people in a P2P order).
* mpesa_confirmed – asks Safaricom whether an STK payment really succeeded before anything is credited
  (M-Pesa callbacks are not signed, so a callback alone proves nothing).
"""
import base64
import logging
import time
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.core.cache import cache
from django.core.files.storage import FileSystemStorage
from django.http import HttpResponse, JsonResponse
from django.utils.deconstruct import deconstructible

logger = logging.getLogger('store.security')


# ── client IP (not spoofable) ────────────────────────────────────────────────

def client_ip(request):
    """The visitor's address as the host's proxy saw it. The first X-Forwarded-For entry is whatever the
    visitor typed, so it is never trusted: PythonAnywhere puts the real address in X-Real-IP and at the
    END of X-Forwarded-For."""
    real = request.META.get('HTTP_X_REAL_IP', '').strip()
    if real:
        return real
    xff = [p.strip() for p in request.META.get('HTTP_X_FORWARDED_FOR', '').split(',') if p.strip()]
    return xff[-1] if xff else request.META.get('REMOTE_ADDR', '') or 'unknown'


# ── private files ────────────────────────────────────────────────────────────

PRIVATE_DIRS = ('kyc_documents', 'kyc_selfies', 'p2p_proofs', 'payment_proofs')


@deconstructible
class PrivateStorage(FileSystemStorage):
    """Files only the site's own views can read (never under /media/)."""
    def __init__(self):
        super().__init__(location=str(settings.PRIVATE_MEDIA_ROOT), base_url=None)

    def url(self, name):
        return '#private-file'           # no public address: served only through views that check who asks


def private_storage():
    return PrivateStorage()


def move_private_files_out_of_media():
    """Move ID documents and payment proofs that were saved under media/ into the private folder."""
    src, dst = Path(settings.MEDIA_ROOT), Path(settings.PRIVATE_MEDIA_ROOT)
    moved = 0
    for d in PRIVATE_DIRS:
        folder = src / d
        if not folder.is_dir():
            continue
        for f in folder.rglob('*'):
            if f.is_file():
                target = dst / f.relative_to(src)
                target.parent.mkdir(parents=True, exist_ok=True)
                if not target.exists():
                    f.replace(target)
                    moved += 1
                else:
                    f.unlink()
    return moved


# ── M-Pesa: confirm with Safaricom ───────────────────────────────────────────

def mpesa_confirmed(checkout_request_id):
    """True only when Safaricom's STK Push Query says this checkout was paid (ResultCode 0)."""
    import requests
    from django_daraja.mpesa.core import MpesaClient
    from django_daraja.mpesa.utils import api_base_url, mpesa_config
    if not checkout_request_id:
        return False
    try:
        env = mpesa_config('MPESA_ENVIRONMENT')
        code = mpesa_config('MPESA_EXPRESS_SHORTCODE') if env == 'sandbox' else mpesa_config('MPESA_SHORTCODE')
        ts = datetime.now().strftime('%Y%m%d%H%M%S')
        pw = base64.b64encode((code + mpesa_config('MPESA_PASSKEY') + ts).encode('ascii')).decode()
        r = requests.post(api_base_url() + 'mpesa/stkpushquery/v1/query', timeout=20,
                          headers={'Authorization': 'Bearer ' + MpesaClient().access_token()},
                          json={'BusinessShortCode': code, 'Password': pw, 'Timestamp': ts,
                                'CheckoutRequestID': checkout_request_id})
        d = r.json()
        return str(d.get('ResultCode')) == '0' and str(d.get('ResponseCode', '0')) == '0'
    except Exception as e:  # noqa: BLE001 - network / config problems mean "not confirmed"
        logger.warning('M-Pesa STK query failed for %s: %s', checkout_request_id, e)
        return False


# ── login / code guessing ────────────────────────────────────────────────────

WINDOW = 15 * 60
# path → (group, max POSTs per IP per WINDOW)
GUARDED = {
    '/login/': ('login', 20), '/accounts/login/': ('login', 20), '/admin/login/': ('login', 20),
    '/api/token/': ('login', 20), '/api/token/refresh/': ('token', 60),
    '/signup/': ('signup', 10), '/accounts/signup/': ('signup', 10),
    '/auth/otp/request/': ('otp-send', 6), '/auth/otp/verify/': ('otp', 12),
    '/accounts/password/reset/': ('reset', 6), '/api/change-password/': ('password', 10),
    '/copy-trade/redeem/': ('redeem', 15), '/lock/unlock/': ('unlock', 30),
}
ACCOUNT_FAILS = 8          # wrong passwords for one account before its sign-in pauses for WINDOW


def _hit(key, limit):
    """Count one attempt; True while still under the limit."""
    cache.add(key, 0, WINDOW)
    try:
        n = cache.incr(key)
    except ValueError:
        cache.set(key, 1, WINDOW)
        n = 1
    return n <= limit


def _acct_key(name):
    return 'thr:acct:' + (name or '').strip().lower()[:150]


def on_login_failed(sender, credentials=None, request=None, **kwargs):
    name = (credentials or {}).get('username') or (credentials or {}).get('email') or ''
    if name:
        _hit(_acct_key(name), 10 ** 6)
        if request is not None:
            logger.warning('Failed sign-in for %r from %s', name[:60], client_ip(request))


def on_login_ok(sender, request=None, user=None, **kwargs):
    if user is not None:
        for n in {user.username, user.email}:
            if n:
                cache.delete(_acct_key(n))


def _too_many(request, msg):
    wants_json = 'application/json' in request.META.get('HTTP_ACCEPT', '') or \
        request.headers.get('x-requested-with') == 'XMLHttpRequest' or request.path.startswith('/api/') or \
        request.content_type == 'application/json'
    if wants_json:
        return JsonResponse({'ok': False, 'success': False, 'error': msg, 'detail': msg}, status=429)
    html = ('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>Too many tries · PATREOAIX</title><body style="margin:0;min-height:100vh;display:grid;place-items:center;'
            'background:#07080c;color:#eef1f6;font:15px/1.5 system-ui,sans-serif;text-align:center;padding:24px">'
            f'<div><h1 style="color:#f5c542;margin:0 0 8px">Too many tries</h1><p style="max-width:420px;color:#9aa3b5">{msg}</p>'
            '<p><a href="/" style="color:#f5c542">Back to the home page</a></p></div></body>')
    r = HttpResponse(html, status=429)
    r['Retry-After'] = str(WINDOW)
    return r


class LoginThrottleMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.method == 'POST':
            rule = GUARDED.get(request.path)
            if rule:
                group, limit = rule
                if not _hit(f'thr:ip:{group}:{client_ip(request)}', limit):
                    logger.warning('Throttled %s from %s', request.path, client_ip(request))
                    return _too_many(request, 'Too many attempts from your connection. For your safety, wait 15 minutes and try again.')
                if group == 'login':
                    name = request.POST.get('login') or request.POST.get('username') or request.POST.get('email') or ''
                    if not name and request.content_type == 'application/json':
                        try:
                            import json
                            body = json.loads(request.body or b'{}')
                            name = body.get('username') or body.get('email') or ''
                        except (ValueError, AttributeError):
                            name = ''
                    if name and (cache.get(_acct_key(name)) or 0) >= ACCOUNT_FAILS:
                        return _too_many(request, 'Too many wrong passwords for this account. Sign-in is paused for 15 minutes; '
                                                  'use "Forgot password" if you are not sure of it.')
        return self.get_response(request)


# ── cross-site requests ──────────────────────────────────────────────────────

def _trusted_origins(request):
    host = request.get_host()
    out = {f'https://{host}', f'http://{host}'}
    for o in getattr(settings, 'CSRF_TRUSTED_ORIGINS', []):
        out.add(o.rstrip('/'))
    return out


def _origin_ok(origin, trusted):
    if origin in trusted:
        return True
    for t in trusted:                                   # wildcard entries like https://*.pythonanywhere.com
        if '*.' in t:
            scheme, rest = t.split('://', 1)
            suffix = rest.replace('*', '', 1)
            if origin.startswith(scheme + '://') and origin.endswith(suffix):
                return True
    return False


SOCIAL_CALLBACKS = ('/accounts/apple/', '/accounts/google/')   # Apple posts its answer back from appleid.apple.com


class OriginGuardMiddleware:
    """Refuse state-changing requests that a page on ANOTHER website sends with the visitor's cookies."""
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.method in ('POST', 'PUT', 'PATCH', 'DELETE') and not request.path.startswith(SOCIAL_CALLBACKS):
            origin = request.META.get('HTTP_ORIGIN')
            if origin and origin != 'null' and not _origin_ok(origin.rstrip('/'), _trusted_origins(request)):
                # payment providers call from their servers (no Origin header); a browser always sends one
                if request.COOKIES.get(settings.SESSION_COOKIE_NAME):
                    logger.warning('Blocked cross-site %s %s from %s', request.method, request.path, origin[:100])
                    return JsonResponse({'ok': False, 'error': 'Request from another website refused.'}, status=403)
        return self.get_response(request)


# ── browser hardening headers ────────────────────────────────────────────────

PERMISSIONS = ('camera=(self), microphone=(), geolocation=(), payment=(self), usb=(), serial=(), bluetooth=(), '
               'magnetometer=(), gyroscope=(), accelerometer=(), interest-cohort=()')


class SecurityHeadersMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        r = self.get_response(request)
        r.setdefault('Permissions-Policy', PERMISSIONS)                 # camera: KYC selfie only
        r.setdefault('X-Content-Type-Options', 'nosniff')
        r.setdefault('Referrer-Policy', 'strict-origin-when-cross-origin')
        r.setdefault('Cross-Origin-Opener-Policy', 'same-origin-allow-popups')   # Google / Apple sign-in pop-ups
        # nobody may put the site in a frame (click-jacking); scripts can't be injected via <base> or plugins
        r.setdefault('Content-Security-Policy', "frame-ancestors 'none'; base-uri 'self'; object-src 'none'; form-action 'self' https:")
        if request.path.startswith(('/lock/', '/accounts/', '/login', '/signup', '/profile', '/wallet', '/api/', '/admin',
                                    '/funding', '/account-operations', '/p2p/', '/kyc')):
            r.setdefault('Cache-Control', 'no-store')                   # no balances / tokens in shared caches
        return r


# ── staff-only file viewer (ID documents / selfies) ──────────────────────────

KYC_FIELDS = {'document_file', 'document_image', 'selfie_image', 'selfie_left', 'selfie_right'}


def kyc_file(request, model, pk, field):
    """/admin/kyc/file/<profile|verification>/<pk>/<field>/ – only staff see a customer's ID."""
    import mimetypes
    from django.http import FileResponse, Http404
    from .models import KYCProfile, KYCVerification
    if not (request.user.is_authenticated and request.user.is_staff):
        raise Http404
    Model = {'profile': KYCProfile, 'verification': KYCVerification}.get(model)
    if Model is None or field not in KYC_FIELDS or not hasattr(Model, field):
        raise Http404
    obj = Model.objects.filter(pk=pk).first()
    f = getattr(obj, field, None) if obj else None
    if not f:
        raise Http404
    try:
        fh = f.open('rb')
    except (FileNotFoundError, OSError):
        raise Http404
    logger.info('Staff %s opened %s %s %s', request.user.username, model, pk, field)
    ctype = mimetypes.guess_type(f.name)[0] or 'application/octet-stream'
    if ctype not in ('image/jpeg', 'image/png', 'image/webp', 'application/pdf'):
        ctype = 'application/octet-stream'                     # never render an uploaded file as a web page
    r = FileResponse(fh, content_type=ctype)
    r['Content-Disposition'] = 'inline'
    r['X-Content-Type-Options'] = 'nosniff'
    r['Content-Security-Policy'] = "default-src 'none'; img-src 'self'; style-src 'unsafe-inline'; sandbox"
    r['Cache-Control'] = 'no-store'
    return r
