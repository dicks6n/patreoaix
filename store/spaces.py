# store/spaces.py
"""
Three sides of one website, picked on the login / signup page and switched any time from the header:
  TRADE  like a broker: wallet, terminal, P2P, funded. Free, no plan needed.
  SCAN   the AI Scanner and signals: pay per scan with M-Pesa or the wallet (store/scan_pay.py), or a plan.
  LEARN  Academy, practice, chart coach: first lessons free, the Academy plan opens everything.

The choice is saved on UserProfile.space and in a cookie (so the login page remembers it before you sign in).
Each side has its own home, sidebar and phone bar; nothing is locked: a link to the other side always works.
"""
SPACES = ('trade', 'scan', 'learn')
COOKIE = 'px_space'
HOME = {'learn': '/academy/', 'trade': '/', 'scan': '/scanner/'}


def clean(v):
    v = str(v or '').lower().strip()
    return v if v in SPACES else ''


def of(request):
    """The visitor's side: saved choice, else cookie, else 'learn' for students (start card), else 'trade'."""
    hit = getattr(request, '_px_space', None)
    if hit:
        return hit
    request._px_space = _of(request)
    return request._px_space


def _of(request):
    user = getattr(request, 'user', None)
    if user is not None and user.is_authenticated:
        from .models import UserProfile
        row = UserProfile.objects.filter(user=user).values('space', 'goal').first() or {}
        if clean(row.get('space')):
            return row['space']
        if clean(request.COOKIES.get(COOKIE)):
            return request.COOKIES[COOKIE]
        return 'learn' if row.get('goal') == 'learn' else 'trade'
    return clean(request.COOKIES.get(COOKIE)) or 'trade'


def save(request, user, space, response=None):
    space = clean(space)
    if not space:
        return ''
    request._px_space = space
    if user is not None and user.is_authenticated:
        from .models import UserProfile
        UserProfile.objects.update_or_create(user=user, defaults={'space': space})
    if response is not None:
        response.set_cookie(COOKIE, space, max_age=365 * 86400, samesite='Lax', secure=request.is_secure())
    return space
