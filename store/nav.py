"""Site navigation in one place.

The sidebar shows only the sections (one short word each). Every page that belongs
to a section shows that section's pages as a row of tabs at the top of the page,
so the rest of the site is linked from inside the pages, where people can see it.
"""
from django.urls import NoReverseMatch, reverse

# (key, label, icon, [(url_name, label, extra url names or prefixes ending in '*', query)])
SECTIONS = [
    ('home', 'Home', 'fa-house', [
        ('dashboard', 'Overview', (), ''),
    ]),
    ('markets', 'Markets', 'fa-chart-simple', [
        ('market_overview', 'Signals', ('live_signals',), ''),
        ('digits_trading', 'Options', (), ''),
        ('ai_gold_page', 'AI Gold Basket', (), ''),
        ('free_signals', 'Free feed', (), ''),
        ('public_results', 'Results', (), ''),
        ('price_alerts', 'Alerts', (), ''),
        ('ai_prediction_models', 'Models', (), ''),
    ]),
    ('trade', 'Trade', 'fa-chart-line', [
        ('trade', 'Trade', (), ''),
        ('mt5_terminal', 'MT5', (), ''),
        ('trading_accounts', 'Accounts', (), ''),
        ('copy_trading', 'Copy', ('copy_trade',), ''),
        ('bot', 'Bot', (), ''),
        ('ai_strategy_builder', 'Strategy', (), ''),
        ('webhooks', 'Webhooks', (), ''),
    ]),
    ('portfolio', 'Portfolio', 'fa-briefcase', [
        ('portfolio', 'Overview', (), ''),
        ('trade_history', 'History', (), ''),
        ('ai_trade_journal', 'Journal', (), ''),
        ('risk_metrics', 'Risk', (), ''),
        ('ai_risk_analyzer', 'Risk AI', (), ''),
    ]),
    ('wallet', 'Wallet', 'fa-wallet', [
        ('funding_deposit', 'Deposit', (), ''),
        ('wallet', 'Wallet', (), ''),
        ('wallet_send', 'Send', (), ''),
        ('p2p', 'P2P', ('p2p_*',), ''),
    ]),
    ('news', 'News', 'fa-newspaper', [
        ('news_sentiment', 'News', (), ''),
        ('economic_calendar', 'Calendar', (), ''),
        ('news_impact', 'NFP · CPI', (), ''),
        ('news_index', 'Releases', ('news_*',), ''),
        ('blog_index', 'Blog', ('blog*',), ''),
    ]),
    ('funded', 'Funded', 'fa-trophy', [
        ('funded', 'Challenges', ('funded_*',), ''),
    ]),
    ('scan', 'Scanner', 'fa-bolt', [
        ('scanner', 'Scanner', (), ''),
    ]),
    ('learn', 'Learn', 'fa-graduation-cap', [
        ('academy', 'Academy', ('academy_course', 'academy_topic', 'academy_lesson'), ''),
        ('academy_practice', 'Practice', (), ''),
        ('chart_ai', 'Chart coach', (), ''),
        ('academy_cheatsheet', 'Cheat sheets', (), ''),
    ]),
    ('account', 'Account', 'fa-user', [
        ('profile', 'Profile', (), ''),
        ('kyc_status', 'Verify ID', ('kyc_*',), ''),
        ('subscription_billing', 'Plan', (), ''),
        ('account_leverage', 'Leverage', (), ''),
        ('notification_settings', 'Notifications', (), ''),
        ('rewards', 'Rewards', (), ''),
        ('referral_dashboard', 'Referrals', (), ''),
        ('platforms_download', 'App', (), ''),
        ('ai_support', 'Help', (), ''),
    ]),
]

# The sidebar: only the essentials, by name. Every other page is a tab inside its section.
# Each side of the site (store/spaces.py) has its own list. Trade is a plain broker: no scanner, no plan prompts.
# (label, icon, url_name, section key)
SIDEBAR = {
    'trade': [
        ('Home', 'fa-house', 'dashboard', 'home'),
        ('Funding', 'fa-circle-dollar-to-slot', 'funding_deposit', 'wallet'),
        ('Trade', 'fa-chart-line', 'trade', 'trade'),
        ('Portfolio', 'fa-briefcase', 'portfolio', 'portfolio'),
        ('P2P', 'fa-people-arrows', 'p2p', 'wallet'),
        ('Funded', 'fa-trophy', 'funded', 'funded'),
        ('News', 'fa-newspaper', 'news_sentiment', 'news'),
        ('Account', 'fa-user', 'profile', 'account'),
    ],
    'scan': [
        ('AI Scanner', 'fa-bolt', 'scanner', 'scan'),
        ('Market Overview', 'fa-earth-americas', 'market_overview', 'markets'),
        ('AI Signal Generator', 'fa-wand-magic-sparkles', 'digits_trading', 'markets'),
        ('Alerts', 'fa-bell', 'price_alerts', 'markets'),
        ('News', 'fa-newspaper', 'news_sentiment', 'news'),
        ('Funding', 'fa-circle-dollar-to-slot', 'funding_deposit', 'wallet'),
        ('Plans', 'fa-crown', 'subscription_billing', 'account'),
        ('Account', 'fa-user', 'profile', 'account'),
    ],
    'learn': [
        ('Academy', 'fa-graduation-cap', 'academy', 'learn'),
        ('Practice', 'fa-gamepad', 'academy_practice', 'learn'),
        ('Chart coach', 'fa-camera', 'chart_ai', 'learn'),
        ('Cheat sheets', 'fa-file-lines', 'academy_cheatsheet', 'learn'),
        ('News', 'fa-newspaper', 'news_sentiment', 'news'),
        ('Plans', 'fa-crown', 'subscription_billing', 'account'),
        ('Account', 'fa-user', 'profile', 'account'),
    ],
}

ADMIN = ('admin', 'Admin', 'fa-gauge', [
    ('admin_dashboard_hub', 'Hub', (), ''),
    ('admin_revenue', 'Revenue', (), ''),
    ('p2p_admin', 'P2P appeals', (), ''),
    ('admin_kyc_queue', 'KYC queue', (), ''),
    ('signal_posters', 'Posters', (), ''),
])


def _matches(name, page):
    url_name, _label, extra, _q = page
    if name == url_name:
        return True
    for e in extra:
        if e.endswith('*') and name.startswith(e[:-1]):
            return True
        if name == e:
            return True
    return False


def _url(url_name, query=''):
    try:
        return reverse(url_name) + (('?' + query) if query else '')
    except NoReverseMatch:
        return ''


_cache = {}


def _built(staff):
    if staff not in _cache:
        out = []
        for key, label, icon, pages in SECTIONS + ([ADMIN] if staff else []):
            items = [{'name': p[0], 'label': p[1], 'url': _url(p[0], p[3]), 'page': p} for p in pages]
            items = [i for i in items if i['url']]
            if items:
                out.append({'key': key, 'label': label, 'icon': icon, 'url': items[0]['url'], 'pages': items})
        _cache[staff] = out
    return _cache[staff]


def find_section(name, staff=False):
    """The section and the page a url name belongs to (exact names win over prefixes)."""
    if not name:
        return None, None
    secs = _built(staff)
    for s in secs:
        for p in s['pages']:
            if p['name'] == name:
                return s, p
    for s in secs:
        for p in s['pages']:
            if _matches(name, p['page']):
                return s, p
    return None, None


def nav(request):
    user = getattr(request, 'user', None)
    staff = bool(user and user.is_authenticated and user.is_staff)
    match = getattr(request, 'resolver_match', None)
    name = match.url_name if match else ''
    sec, page = find_section(name, staff)
    try:
        from .spaces import of as _space
        space = _space(request) if user and user.is_authenticated else 'trade'
    except Exception:
        space = 'trade'
    side = [{'label': l, 'icon': i, 'name': n, 'sec': k, 'url': _url(n)} for l, i, n, k in SIDEBAR.get(space) or SIDEBAR['trade']]
    if staff:
        side.append({'label': 'Admin', 'icon': 'fa-gauge', 'name': 'admin_dashboard_hub', 'sec': 'admin', 'url': _url('admin_dashboard_hub')})
    side = [x for x in side if x['url']]
    pname = page['name'] if page else ''
    hit = next((x for x in side if x['name'] == pname), None) or \
        next((x for x in side if sec and x['sec'] == sec['key']), None)
    for x in side:
        x['on'] = x is hit
    return {
        'px_sidebar': side,
        'px_sections': _built(staff),
        'px_section': sec['key'] if sec else '',
        'px_section_pages': sec['pages'] if sec and len(sec['pages']) > 1 else [],
        'px_page': page['name'] if page else '',
    }
