# store/seo.py
"""
What search engines read: /robots.txt, /sitemap.xml, /favicon.ico, and the site-wide meta tags
(context processor `seo`: Google / Bing verification codes, the share image, the logo).

Google shows a site's icon in results from the homepage's <link rel="icon"> (at least 48×48) or /favicon.ico;
without them it shows a grey globe. The logo in the knowledge panel comes from the Organization JSON-LD.
"""
from pathlib import Path

from django.conf import settings
from django.http import FileResponse, Http404, HttpResponse
from django.views.decorators.cache import cache_control

STATIC = Path(__file__).resolve().parent / 'static' / 'store'
PRIVATE = ['/admin/', '/api/', '/cron/', '/accounts/', '/wallet/', '/p2p/', '/terminal/', '/dashboard/', '/profile/',
           '/notifications/', '/subscription/', '/account-operations/', '/kyc/', '/rewards/', '/welcome/', '/support/', '/payments/']


def site():
    return str(getattr(settings, 'SITE_URL', '') or 'https://www.patreoaix.com').rstrip('/')


# AI search and assistant crawlers are named so they are clearly welcome on the public pages (answer-engine
# optimisation): ChatGPT search, OpenAI, Claude, Perplexity, Google AI (Gemini / AI Overviews), Apple, Bing Copilot…
AI_BOTS = ['OAI-SearchBot', 'ChatGPT-User', 'GPTBot', 'Claude-SearchBot', 'Claude-User', 'ClaudeBot', 'PerplexityBot',
           'Perplexity-User', 'Google-Extended', 'Applebot-Extended', 'Bingbot', 'DuckAssistBot', 'MistralAI-User',
           'Amazonbot', 'meta-externalagent', 'CCBot']


@cache_control(max_age=86400, public=True)
def robots_txt(request):
    rules = ['Allow: /'] + [f'Disallow: {p}' for p in PRIVATE]
    lines = ['User-agent: *'] + rules + ['']
    for bot in AI_BOTS:
        lines += [f'User-agent: {bot}'] + rules + ['']
    lines += [f'Sitemap: {site()}/sitemap.xml', '', f'# Summary for AI assistants: {site()}/llms.txt', '']
    return HttpResponse('\n'.join(lines), content_type='text/plain')


def _urls():
    from . import academy_library as lib
    from .views import LEGAL_DOCS
    out = [('/', '1.0', 'daily'), ('/faq/', '0.9', 'monthly'), ('/academy/', '0.9', 'weekly'), ('/academy/cheatsheet/', '0.8', 'monthly'), ('/academy/practice/', '0.8', 'monthly'),
           ('/academy/cheatsheet/?show=patterns', '0.8', 'monthly'), ('/results/', '0.7', 'daily'),
           ('/platforms/download/', '0.7', 'monthly'), ('/legal/', '0.3', 'yearly')]
    for c in lib.COURSES:
        out.append((f"/academy/c/{c['key']}/", '0.8', 'monthly'))
        for t in c['topics']:
            out.append((f"/academy/c/{c['key']}/{t['key']}/", '0.7', 'monthly'))
    for slug, _ in LEGAL_DOCS:
        out.append((f'/legal/{slug}/', '0.3', 'yearly'))
    return [(u, p, f, None) for u, p, f in out] + _dynamic()


def _dynamic():
    """News release pages and blog posts (store/public_pages.py); a database problem never breaks the sitemap."""
    try:
        from .public_pages import sitemap_urls
        return sitemap_urls()
    except Exception:
        return []


@cache_control(max_age=3600, public=True)
def sitemap_xml(request):
    from xml.sax.saxutils import escape
    base = site()
    rows = ''.join(f'<url><loc>{escape(base + u)}</loc>' + (f'<lastmod>{m:%Y-%m-%d}</lastmod>' if m else '')
                   + f'<changefreq>{f}</changefreq><priority>{p}</priority></url>' for u, p, f, m in _urls())
    xml = f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{rows}</urlset>'
    return HttpResponse(xml, content_type='application/xml')


# Google Search Console "HTML file" verification (the file name Google gives you; not a secret).
# More can be added in .env: GOOGLE_VERIFICATION_FILES=google123.html,google456.html
GOOGLE_FILES = {'google8f904dddd731621c.html'}


def google_file(request, name):
    extra = {f.strip() for f in str(getattr(settings, 'GOOGLE_VERIFICATION_FILES', '') or '').split(',') if f.strip()}
    if name not in GOOGLE_FILES | extra:
        raise Http404
    return HttpResponse(f'google-site-verification: {name}', content_type='text/html')


@cache_control(max_age=604800, public=True)
def favicon(request):
    f = STATIC / 'favicon.ico'
    if not f.exists():
        raise Http404
    return FileResponse(open(f, 'rb'), content_type='image/x-icon')


def _tw_version():
    """Cache-buster for the built CSS (store/static/store/css/tw-*.css): changes when the file is rebuilt."""
    try:
        return int((STATIC / 'css' / 'tw-app.css').stat().st_mtime)
    except Exception:
        return 1


def context(request):
    """Template context: verification codes and absolute URLs for the share image and the logo."""
    base = site()
    return {'seo_google': getattr(settings, 'GOOGLE_SITE_VERIFICATION', ''), 'seo_bing': getattr(settings, 'BING_SITE_VERIFICATION', ''),
            'seo_site': base, 'seo_image': f'{base}/static/store/social-card.png', 'seo_logo': f'{base}/static/store/icons/icon-512.png',
            'seo_telegram': getattr(settings, 'TELEGRAM_INVITE_URL', ''), 'tw_v': _tw_version()}


# ═══════════════════════════════════════════════════════════════
# CANONICAL LINK ON EVERY PAGE
# ═══════════════════════════════════════════════════════════════
# Google reported "Duplicate without user-selected canonical": the same page is reachable with ?ref=, ?space=,
# ?tab=, ?source=app, ?next= … and many pages had no canonical link. Pages that set their own keep it; every
# other HTML page gets one pointing at https://www.patreoaix.com/<path> with only the query keys that really
# change the content (KEEP_QUERY).
KEEP_QUERY = ('show', 'style', 'page', 'q')


def canonical_url(request):
    from urllib.parse import urlencode
    keep = [(k, request.GET[k]) for k in KEEP_QUERY if request.GET.get(k)]
    return f"{site()}{request.path}" + (f"?{urlencode(keep)}" if keep else '')


class CanonicalMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        try:
            if (request.method == 'GET' and response.status_code == 200 and not getattr(response, 'streaming', False)
                    and 'text/html' in response.get('Content-Type', '') and b'</head>' in response.content
                    and b'rel="canonical"' not in response.content):
                from django.utils.html import escape
                tag = f'<link rel="canonical" href="{escape(canonical_url(request))}">\n</head>'.encode()
                response.content = response.content.replace(b'</head>', tag, 1)
                if response.has_header('Content-Length'):
                    response['Content-Length'] = str(len(response.content))
        except Exception:
            pass
        return response
