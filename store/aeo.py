# store/aeo.py
"""
Answer-engine optimisation (AEO): what AI assistants and AI search (ChatGPT search, Google AI Overviews, Perplexity,
Claude, Copilot) read to answer questions about PATREOAIX.

  /faq/       plain questions with short, direct answers + FAQPage JSON-LD (the format answer engines quote)
  /llms.txt   a Markdown summary of the site with its main links (https://llmstxt.org)

Numbers (fees, prices, leverage, lesson count…) are read from the code, like the legal pages, so the answers never
go stale. Keep answers factual: no promises of profit, and the risk warning stays in.
"""
import json

from django.conf import settings
from django.http import HttpResponse
from django.shortcuts import render
from django.utils.safestring import mark_safe
from django.views.decorators.cache import cache_control

from .seo import site


def _facts():
    """Live numbers from the code; any part that fails falls back to None and its sentence is left out."""
    f = {'email': getattr(settings, 'SUPPORT_EMAIL', '') or 'patreoaix@gmail.com'}
    try:
        from . import p2p
        f['p2p_fee'] = p2p.fee_pct()
        f['p2p_currencies'] = len(p2p.CURRENCIES)
    except Exception:
        pass
    try:
        from . import prop_firm as pf
        prices = [p for t in pf.PRICES.values() for p in t.values()]
        f['prop_from'] = min(prices)
        f['prop_sizes'] = (min(pf.SIZES), max(pf.SIZES))
        f['prop_split'] = sorted({r.get('split') for r in pf.RULES.values() if r.get('split')})
        f['prop_payout_days'] = pf.PAYOUT_EVERY_DAYS
    except Exception:
        pass
    try:
        from . import academy_library as lib
        f['lessons'] = lib.total_topics()
        f['courses'] = len(lib.COURSES)
    except Exception:
        pass
    try:
        from . import mt5_service as mt5
        f['lev_default'] = mt5.DEFAULT_LEVERAGE
        f['lev_max'] = max(mt5.LEVERAGE_CHOICES)
        f['margin_call'] = int(mt5.MARGIN_CALL_LEVEL)
        f['stop_out'] = int(mt5.STOP_OUT_LEVEL)
    except Exception:
        pass
    return f


def _money(v):
    return f"${v:,.0f}"


def faq_items():
    """[(section, [(question, answer), …]), …] — answers are plain text, 1–4 sentences, direct first."""
    f = _facts()
    try:
        from . import scan_pay
        _p = scan_pay.packs(usd=False)
        scan_from = _p[0]['kes'] if _p else None
    except Exception:
        scan_from = None
    split = ' or '.join(f'{s}%' for s in f.get('prop_split', [])) if f.get('prop_split') else None
    about = [
        ("What is PATREOAIX?",
         "PATREOAIX is an online trading platform with AI trading signals for gold, forex, oil, indices and crypto, an "
         "MT5-style trading terminal, P2P USDT trading with M-Pesa and other local payment methods, funded trader "
         "challenges and a free trading academy, all in one account."),
        ("Who is PATREOAIX for?",
         "Beginner and experienced traders who want AI signals with clear entry, stop loss and targets, a phone-first "
         "terminal, and an easy way to fund an account with local money such as M-Pesa."),
        ("Is PATREOAIX free?",
         "Trading is free: open an account, deposit, trade and withdraw with no subscription, like any broker. The AI "
         "Scanner is separate: pay per scan with M-Pesa or your wallet" + (f", from KES {scan_from}" if scan_from else '') +
         ", or take a Trader, Pro or VIP plan for unlimited scans and signals. The first academy lessons are free too; "
         "funded challenges and P2P trades have their own fee, shown before you pay."),
        ("Do I need a subscription to trade?",
         "No. Trading on PATREOAIX needs no plan: you only need a funded wallet, and an ID check before your first withdrawal. "
         "Plans are only for the AI Scanner, signals, bots and the full academy."),
        ("Does PATREOAIX have an app?",
         "Yes. Android users can install the APK from the download page, and iPhone or iPad users can add PATREOAIX to "
         "the Home Screen from Safari; it then opens full screen like an app."),
    ]
    signals = [
        ("How do the PATREOAIX AI signals work?",
         "The AI scans forex, gold, oil, indices and crypto around the clock and turns what it finds into graded signals "
         "(A+, A, B) with an entry, a stop loss and targets. A coach says when to enter, and every signal has a risk "
         "calculator so you can size the trade."),
        ("Are the AI signals accurate?",
         "No signal is always right. Each one is graded by confidence (A+, A, B) and comes with a stop loss and a risk "
         "calculator so a losing trade stays small. Signals are statistical estimates from past data, not guarantees."),
        ("What is the AI Gold Basket?",
         "AI Gold Basket is an automated gold strategy. When it is switched on it trades gold, and it can also trade "
         "markets that historically move with gold, such as silver, platinum and some USD pairs, using smaller risk on "
         "those linked markets."),
        ("Can I copy signals automatically?",
         "Yes. AI Copy Trading can place signals for you on the PATREOAIX terminal or on your own connected Deriv "
         "account. You can switch it off at any time and you remain responsible for the trades."),
    ]
    trading = [
        ("What can I trade on PATREOAIX?",
         "Forex pairs, gold and silver, oil, stock indices and crypto such as Bitcoin, on the MT5-style terminal on "
         "phone or computer, with charts, drawing tools, pending orders, stop loss and take profit."),
        ("What leverage does PATREOAIX offer?",
         (f"The default leverage is 1:{f['lev_default']} and you can choose up to 1:{f['lev_max']} in settings; larger "
          "balances get lower maximum leverage. Leverage multiplies both profits and losses.")
         if f.get('lev_default') else None),
        ("What are the margin call and stop-out levels?",
         (f"You get a margin call warning at a {f['margin_call']}% margin level, and positions are closed automatically "
          f"from the biggest loser at a {f['stop_out']}% margin level. Negative balance protection means your balance "
          "cannot go below zero.") if f.get('stop_out') else None),
        ("Can I practise with a demo account?",
         "Yes. You can open free demo accounts with virtual money from $100 to $100,000 and trade them on the same "
         "terminal as a real account."),
    ]
    money = [
        ("How do I deposit on PATREOAIX?",
         "Open Funding → Deposit and pay with M-Pesa or USDT (TRC20), or buy USDT on the P2P marketplace with M-Pesa and "
         "other local payment methods. Real-money trading and withdrawals need verified ID (KYC)."),
        ("How does P2P USDT with M-Pesa work?",
         "You pick a buyer's or seller's ad, pay or receive local money such as M-Pesa directly, and the USDT is held in "
         "escrow until the seller confirms payment. "
         + (f"There are {f['p2p_currencies']} local currencies and a {f['p2p_fee']}% fee per trade." if f.get('p2p_fee') is not None else "")
         + " Escrow protects the coins, not the local money, so follow the P2P rules."),
        ("How do withdrawals work?",
         "Request a withdrawal from your wallet once your ID is approved. Withdrawals go to M-Pesa, USDT or bank after a "
         "review, and you can follow the status in your wallet history."),
        ("Do I need to verify my identity (KYC)?",
         "You can sign up, learn and use demo accounts without KYC. Verifying your ID unlocks real trading, "
         "withdrawals, higher transfer limits and cash rewards, and is usually approved within minutes."),
    ]
    funded = [
        ("What is a PATREOAIX funded challenge?",
         "You pay a one-time fee, trade a simulated account, and if you reach the profit target without breaking the "
         "daily and maximum loss limits you get a funded account and share the profits."
         + (f" Accounts range from {_money(f['prop_sizes'][0])} to {_money(f['prop_sizes'][1])} and fees start at "
            f"{_money(f['prop_from'])}." if f.get('prop_from') else "")),
        ("How much profit do funded traders keep?",
         (f"Funded accounts pay {split} of the profit depending on the challenge type, with payouts available every "
          f"{f['prop_payout_days']} days once the rules are met.") if split else None),
    ]
    learn = [
        ("Is there a free trading course?",
         (f"Yes. The PATREOAIX Trading Academy has {f['lessons']} free lessons in {f['courses']} courses on "
          "candlesticks, chart patterns, risk management, forex, gold and crypto, with real chart examples, quizzes and "
          "cheat sheets.") if f.get('lessons') else
         "Yes. The PATREOAIX Trading Academy has free lessons on candlesticks, chart patterns, risk management, forex, "
         "gold and crypto."),
        ("Where can I see NFP, CPI and FOMC results?",
         "The free news pages show every NFP, CPI, FOMC, PPI and GDP release with the actual number, the forecast, and "
         "how far gold, EUR/USD, USD/JPY and Bitcoin moved after it, and the economic calendar shows this week's releases."),
    ]
    safety = [
        ("Is trading on PATREOAIX risky?",
         "Yes. Forex, CFDs and crypto are leveraged and high risk, and most retail traders lose money. Only trade money "
         "you can afford to lose; nothing on PATREOAIX is personal investment advice."),
        ("Is PATREOAIX allowed in my country?",
         "Rules for trading and crypto differ by country. It is your responsibility to check that you may use these "
         "services where you live and to pay any taxes due."),
        ("How do I contact PATREOAIX support?",
         f"Email {f['email']}, use the contact form, or open a ticket in the Help Center after signing in."),
    ]
    sections = [('About PATREOAIX', about), ('AI signals', signals), ('Trading', trading),
                ('Deposits, P2P and withdrawals', money), ('Funded challenges', funded), ('Learning', learn),
                ('Risk and support', safety)]
    return [(name, [(q, a) for q, a in rows if a]) for name, rows in sections]


def faq_ld(items):
    base = site()
    return mark_safe(json.dumps({
        '@context': 'https://schema.org',
        '@graph': [
            {'@type': 'FAQPage', '@id': f'{base}/faq/#faq', 'url': f'{base}/faq/', 'name': 'PATREOAIX FAQ',
             'inLanguage': 'en', 'isPartOf': {'@id': f'{base}/#site'}, 'about': {'@id': f'{base}/#org'},
             'mainEntity': [{'@type': 'Question', 'name': q, 'acceptedAnswer': {'@type': 'Answer', 'text': a}}
                            for _, rows in items for q, a in rows]},
            {'@type': 'BreadcrumbList', 'itemListElement': [
                {'@type': 'ListItem', 'position': 1, 'name': 'PATREOAIX', 'item': f'{base}/'},
                {'@type': 'ListItem', 'position': 2, 'name': 'FAQ', 'item': f'{base}/faq/'}]},
        ],
    }, ensure_ascii=False).replace('</', '<\\/'))


def faq_view(request):
    items = faq_items()
    return render(request, 'store/faq.html', {'sections': items, 'ld': faq_ld(items),
                                              'count': sum(len(r) for _, r in items)})


# Pages an assistant should know about, with one line each (shown in /llms.txt)
KEY_PAGES = [
    ('/', 'Home', 'What PATREOAIX is and how to start'),
    ('/faq/', 'FAQ', 'Short answers about signals, trading, deposits, P2P, funded challenges, KYC and risk'),
    ('/academy/', 'Trading Academy', 'Free lessons on candlesticks, patterns, risk management, forex, gold and crypto'),
    ('/academy/cheatsheet/', 'Cheat sheets', 'Patterns on one page with pictures and how to trade them'),
    ('/calendar/', 'Economic calendar', "This week's NFP, CPI, FOMC and other high-impact releases"),
    ('/news/', 'News results', 'Actual vs forecast for each big release and how gold, forex and Bitcoin moved'),
    ('/blog/', 'Weekly outlook', 'Market outlook posts'),
    ('/platforms/download/', 'Apps', 'Android APK and iPhone / iPad Home Screen app'),
    ('/legal/about/', 'About', 'What PATREOAIX stands for and how to contact it'),
    ('/legal/risk/', 'Risk disclosure', 'Leverage, AI signals, copy trading, P2P and funded challenge risks'),
    ('/legal/p2p/', 'P2P rules', 'How escrow, payment methods, fees and disputes work'),
    ('/legal/funded/', 'Funded challenge rules', 'Targets, loss limits, profit split and payouts'),
    ('/legal/terms/', 'Terms of Service', ''),
    ('/legal/privacy/', 'Privacy Policy', ''),
]


@cache_control(max_age=86400, public=True)
def llms_txt(request):
    base = site()
    lines = [
        '# PATREOAIX', '',
        '> PATREOAIX is an online trading platform: AI trading signals for gold, forex, oil, indices and crypto with entry, '
        'stop loss and targets; an MT5-style trading terminal for phone and computer; P2P USDT trading with M-Pesa and other '
        'local payment methods with escrow; funded trader challenges; and a free trading academy.', '',
        'Trading is high risk and most retail traders lose money. Signals are statistical estimates, not advice. '
        f'Support: {_facts()["email"]}.', '',
        '## Main pages', '',
    ]
    lines += [f'- [{name}]({base}{path})' + (f': {note}' if note else '') for path, name, note in KEY_PAGES]
    lines += ['', '## FAQ', '']
    for section, rows in faq_items():
        lines.append(f'### {section}')
        lines.append('')
        for q, a in rows:
            lines.append(f'- **{q}** {a}')
        lines.append('')
    lines += ['## Optional', '', f'- [Sitemap]({base}/sitemap.xml): every public page', '']
    return HttpResponse('\n'.join(lines), content_type='text/plain; charset=utf-8')
