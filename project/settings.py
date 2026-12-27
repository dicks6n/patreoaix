import os  #
from pathlib import Path  #
from dotenv import load_dotenv  #

# Build paths inside the project like this: BASE_DIR / 'subdir'.  #
BASE_DIR = Path(__file__).resolve().parent.parent  #
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'  #
# Load environment variables from .env file  #
load_dotenv(os.path.join(BASE_DIR, '.env'))  #

# =============================================
# DERIV API CONFIGURATION
# ==========================================
# Deriv OAuth Configuration
# ==========================================
import logging


import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Access your OANDA credentials
OANDA_API_TOKEN = os.environ.get('OANDA_API_TOKEN')
OANDA_ACCOUNT_ID = os.environ.get('OANDA_ACCOUNT_ID')

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
        },
    },
    'loggers': {
        # Silence the noisy static/dev-server access logs
        'django.server': {
            'handlers': ['console'],
            'level': 'WARNING',  # ← Only show WARNING and above (hides 200s)
            'propagate': False,
        },
    },
}


DERIV_APP_ID = os.environ.get('DERIV_APP_ID', '34mjct1dBCmYao65TsMoD')
# App ID for Deriv's public market-data websocket (ticks, candles, digit settlement). 1089 is Deriv's
# shared test app; put your own app's numeric ID here if Deriv stops serving 1089.
DERIV_WS_APP_ID = os.environ.get('DERIV_WS_APP_ID', '1089')
# Force a market-data socket URL (default: Deriv's new public endpoint, then the legacy one)
DERIV_PUBLIC_WS_URL = os.environ.get('DERIV_PUBLIC_WS_URL', '')
# Deriv login return address. Empty = this site's own /deriv-callback/ on the address the visitor uses
# (https://www.patreoaix.com/deriv-callback/ live, http://127.0.0.1:8000/deriv-callback/ on the laptop).
# Register the live one in your Deriv app.
DERIV_OAUTH_REDIRECT = os.environ.get('DERIV_OAUTH_REDIRECT', '')
DERIV_OAUTH_SCOPES = 'read trade'
# Real-money Deriv trading from the site (digits + Multipliers). Off unless both are set:
#   DERIV_REAL_TRADING=True and TOKEN_ENCRYPTION_KEY (tokens are then stored encrypted, store/fields.py)
DERIV_REAL_TRADING = os.environ.get('DERIV_REAL_TRADING', 'True')    # still needs TOKEN_ENCRYPTION_KEY
DERIV_REAL_MAX_STAKE = os.environ.get('DERIV_REAL_MAX_STAKE', '50')     # USD per contract
TOKEN_ENCRYPTION_KEY = os.environ.get('TOKEN_ENCRYPTION_KEY', '')
# First-deposit bonus (store/bonus.py): % of the first deposit, its cap, and the trading volume (× bonus)
# needed before the bonus can be withdrawn. FIRST_DEPOSIT_BONUS_PCT=0 turns it off.
FIRST_DEPOSIT_BONUS_PCT = os.environ.get('FIRST_DEPOSIT_BONUS_PCT', '100')
FIRST_DEPOSIT_BONUS_MAX = os.environ.get('FIRST_DEPOSIT_BONUS_MAX', '500')
BONUS_TURNOVER_X = os.environ.get('BONUS_TURNOVER_X', '10')
# Referrals: the invited friend and the inviter each get this many days of Pro (inviter: once the friend deposits
# or is verified), at most REFERRAL_MAX_REWARDS_PER_MONTH inviter rewards a month. 0 turns it off.
REFERRAL_PRO_DAYS = os.environ.get('REFERRAL_PRO_DAYS', '7')
REFERRAL_MAX_REWARDS_PER_MONTH = os.environ.get('REFERRAL_MAX_REWARDS_PER_MONTH', '10')

# Push notifications (installable app / browser). Generate once: python manage.py vapid_keys
VAPID_PUBLIC_KEY = os.environ.get('VAPID_PUBLIC_KEY', '')
VAPID_PRIVATE_KEY = os.environ.get('VAPID_PRIVATE_KEY', '')
VAPID_EMAIL = os.environ.get('VAPID_EMAIL', '')
# Android app instant notifications: path to the Firebase service-account JSON (on the server, never in git)
FIREBASE_CREDENTIALS = os.environ.get('FIREBASE_CREDENTIALS', '')

# Beginner academy (/academy/): finishing all lessons gives ACADEMY_PRO_DAYS of Pro once. With
# ACADEMY_REQUIRED_FOR_BONUS=True the first-deposit bonus is only paid after the academy is finished.
ACADEMY_PRO_DAYS = os.environ.get('ACADEMY_PRO_DAYS', '3')
ACADEMY_REQUIRED_FOR_BONUS = os.environ.get('ACADEMY_REQUIRED_FOR_BONUS', 'False')

# P2P marketplace (/p2p/): real wallets, KYC required. Fee % per trade.
P2P_FEE_PCT = os.environ.get('P2P_FEE_PCT', '0.2')
# =============================================
# NOWCRYPTO API CONFIGURATION
# =============================================

TWELVEDATA_API_KEY = os.environ.get('TWELVEDATA_API_KEY', '')          # in .env (never in the code: the repo is public)


# ==========================================
# BINANCE API CONFIGURATION
# ==========================================
import os

BINANCE_API_KEY = os.getenv('BINANCE_API_KEY', '')
BINANCE_API_SECRET = os.getenv('BINANCE_API_SECRET', '')
BINANCE_TESTNET = os.getenv('BINANCE_TESTNET', 'False') == 'True'
import os
# ==========================================
# SMS / TWILIO CONFIGURATION
# ==========================================
TWILIO_ACCOUNT_SID = os.environ.get('TWILIO_ACCOUNT_SID', '')
TWILIO_AUTH_TOKEN = os.environ.get('TWILIO_AUTH_TOKEN', '')
TWILIO_PHONE_NUMBER = os.environ.get('TWILIO_PHONE_NUMBER', '')

# ⚠️ Set to True AFTER you upgrade your Twilio account
# While False, SMS will use Twilio's predefined trial templates
TWILIO_UPGRADED = os.environ.get('TWILIO_UPGRADED', 'False') == 'True'

# Master switch
SMS_ENABLED = os.environ.get('SMS_ENABLED', 'True') == 'True'

# Per-category flags
SMS_OTP_ENABLED = True
SMS_DEPOSIT_ENABLED = True
SMS_WITHDRAWAL_ENABLED = True
SMS_TRADE_ENABLED = True
SMS_SECURITY_ENABLED = True
SMS_REFERRAL_ENABLED = True

# OTP settings
SMS_OTP_EXPIRY_SECONDS = 300  # 5 minutes
SMS_OTP_LENGTH = 6

# Rate limiting (per user, per template, per hour)
SMS_RATE_LIMIT_PER_HOUR = 10
# settings.py
NOWPAYMENTS_API_KEY = os.getenv('NOWPAYMENTS_API_KEY', '')
NOWPAYMENTS_IPN_SECRET = os.getenv('NOWPAYMENTS_IPN_SECRET', '')
NOWPAYMENTS_SANDBOX = os.getenv('NOWPAYMENTS_SANDBOX', 'False') == 'True'   # live by default; True only for testing
# Card payments (store/paystack.py): keys from dashboard.paystack.com → Settings → API Keys & Webhooks
PAYSTACK_SECRET_KEY = os.getenv('PAYSTACK_SECRET_KEY', '')
PAYSTACK_PUBLIC_KEY = os.getenv('PAYSTACK_PUBLIC_KEY', '')
PAYSTACK_CURRENCY = os.getenv('PAYSTACK_CURRENCY', 'KES')
PAYSTACK_USD_RATE = os.getenv('PAYSTACK_USD_RATE', '130')
PAYSTACK_DEPOSITS = os.getenv('PAYSTACK_DEPOSITS', 'True')
# Card deposits are shown as "Coming soon" until this is True (needs the Paystack keys above too).
CARD_DEPOSITS_ENABLED = os.getenv('CARD_DEPOSITS_ENABLED', 'False')
PAYSTACK_MIN_DEPOSIT = os.getenv('PAYSTACK_MIN_DEPOSIT', '10')
PAYSTACK_MAX_DEPOSIT = os.getenv('PAYSTACK_MAX_DEPOSIT', '2000')
PAYSTACK_CHANNELS = os.getenv('PAYSTACK_CHANNELS', 'card')

# =============================================
# SECURITY & DEPLOYMENT
# =============================================
# Same code on the laptop and on the server: everything that differs comes from .env
#   laptop: DEBUG=True (default)        server: DEBUG=False, SITE_DOMAIN=patreoaix.com
# on PythonAnywhere (which sets PYTHONANYWHERE_DOMAIN) DEBUG is off unless .env says DEBUG=True: an error page must
# never show the server's paths and settings to visitors
DEBUG = os.getenv('DEBUG', 'False' if os.getenv('PYTHONANYWHERE_DOMAIN') else 'True').strip().lower() in ('true', '1', 'yes')
SECRET_KEY = os.getenv('SECRET_KEY') or ('django-insecure-local-dev-only' if DEBUG else None)
if not SECRET_KEY:
    raise RuntimeError('Set SECRET_KEY in .env on the server (python -c "import secrets; print(secrets.token_urlsafe(50))")')

SITE_DOMAIN = os.getenv('SITE_DOMAIN', 'patreoaix.com')
# links in posts, emails and callbacks use the www address: PythonAnywhere serves www.<domain>; the bare domain
# only works once the registrar forwards it to www (set SITE_URL=https://patreoaix.com to change this)
SITE_URL = os.getenv('SITE_URL', f'https://www.{SITE_DOMAIN}').rstrip('/')
PUBLIC_HOST = SITE_URL.split('://', 1)[-1]                       # what posters and captions print
ON_PYTHONANYWHERE = bool(os.getenv('PYTHONANYWHERE_DOMAIN'))      # set by PythonAnywhere itself

ALLOWED_HOSTS = [SITE_DOMAIN, f'www.{SITE_DOMAIN}', '.pythonanywhere.com', 'localhost', '127.0.0.1']
ALLOWED_HOSTS += [h.strip() for h in os.getenv('EXTRA_ALLOWED_HOSTS', '').split(',') if h.strip()]
if DEBUG:
    ALLOWED_HOSTS.append('*')

# Django refuses https form posts (login, signup, trades …) from origins not listed here
CSRF_TRUSTED_ORIGINS = [f'https://{SITE_DOMAIN}', f'https://www.{SITE_DOMAIN}', 'https://*.pythonanywhere.com']
if DEBUG:      # laptop only: phone testing over the LAN and temporary tunnels (never trusted on the live site)
    ALLOWED_HOSTS += ['192.168.100.74', '.loca.lt', '.trycloudflare.com']
    CSRF_TRUSTED_ORIGINS += ['https://*.loca.lt', 'https://*.trycloudflare.com']

SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
SESSION_COOKIE_SECURE = not DEBUG          # cookies only over https on the live site
SECURE_SSL_REDIRECT = (not DEBUG) and os.getenv('SECURE_SSL_REDIRECT', 'True') == 'True'   # http:// → https://
CSRF_COOKIE_SECURE = not DEBUG
# Strict HTTPS: browsers refuse plain http:// for a year once they have seen the site (live site only)
SECURE_HSTS_SECONDS = 0 if DEBUG else int(os.getenv('SECURE_HSTS_SECONDS', '31536000'))
SECURE_HSTS_INCLUDE_SUBDOMAINS = False
SESSION_COOKIE_HTTPONLY = True             # page scripts can never read the sign-in cookie
SESSION_COOKIE_SAMESITE = 'Lax'            # other websites can't send forms with your sign-in
CSRF_COOKIE_SAMESITE = 'Lax'
X_FRAME_OPTIONS = 'DENY'                  # no site (not even ours) may show these pages in a frame
SECURE_CROSS_ORIGIN_OPENER_POLICY = 'same-origin-allow-popups'   # Google / Apple sign-in windows still work

# PythonAnywhere (and plain WSGI hosts) have no websockets: pages poll the REST endpoints instead
WEBSOCKETS_ENABLED = os.getenv('WEBSOCKETS_ENABLED', 'False' if ON_PYTHONANYWHERE else 'True') == 'True'

# =============================================
# APPLICATION DEFINITION
# =============================================
INSTALLED_APPS = [
    'daphne',  #
    'hide_admin.apps.HideAdminConfig',
   # 'django.contrib.admin',  #
    'django.contrib.auth',  #
    'django.contrib.contenttypes',  #
    'django.contrib.sessions',  #
    'django.contrib.messages',  #
    'django.contrib.staticfiles',  #
    'store.apps.StoreConfig',  #
    'channels',  #
    'django_daraja',  #
    'django.contrib.sites',  #
    'allauth',  #
    'allauth.account',  #
    'allauth.socialaccount',  #
    'allauth.socialaccount.providers.google',  #
    'allauth.socialaccount.providers.apple',  #
    'rest_framework',
    'rest_framework_simplejwt',
]
SITE_ID = 1  #



ASGI_APPLICATION = 'project.asgi.application'  #
WSGI_APPLICATION = 'project.wsgi.application'  #

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',  #
    'store.security.SecurityHeadersMiddleware',    # browser hardening headers (store/security.py)
    'django.contrib.sessions.middleware.SessionMiddleware',  #
    'django.middleware.common.CommonMiddleware',  #
    'store.security.OriginGuardMiddleware',        # refuse POSTs that pages on other websites send (store/security.py)
    'store.security.LoginThrottleMiddleware',      # stop password / code guessing (store/security.py)
    'django.middleware.csrf.CsrfViewMiddleware',  #
    'django.contrib.auth.middleware.AuthenticationMiddleware',  #
    'allauth.account.middleware.AccountMiddleware',  #
    'store.applock.AppLockMiddleware',             # screen lock: PIN / Face ID / password after minutes away (store/applock.py)
    'store.rewards.DailyVisitMiddleware',          # rewards: first visit of the day (points + streak)
    'store.seo.CanonicalMiddleware',               # search engines: one canonical address per page (store/seo.py)
    'django.contrib.messages.middleware.MessageMiddleware',  #
    'django.middleware.clickjacking.XFrameOptionsMiddleware',  #
]

ROOT_URLCONF = 'project.urls'  #

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',  #
        'DIRS': [],  #
        'APP_DIRS': True,  #
        'OPTIONS': {
            'builtins': ['store.templatetags.pxsafe'],    # {{ data|js }}: JSON inside <script>, escaped
            'context_processors': [
                'store.seo.context',   # search engines: verification codes, share image, logo
                'django.template.context_processors.request',  #
                'django.contrib.auth.context_processors.auth',  #
                'django.contrib.messages.context_processors.messages',
                'store.context_processors.kyc_status',
                'store.context_processors.site_flags',
                'store.context_processors.membership',
                'store.context_processors.promos',
                'store.context_processors.p2p_attention',
                'store.nav.nav',             # sidebar sections + the tabs row inside each page
  #
            ],
        },
    },
]

# =============================================
# CHANNELS & WEBSOCKET LAYER
# =============================================
CHANNEL_LAYERS = {
    'default': {
        'BACKEND': 'channels.layers.InMemoryChannelLayer',  #
    },
}

# =============================================
# DATABASE
# =============================================
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',  #
        # DB_PATH: another database file (e.g. a presentation copy with sample data); default db.sqlite3
        # (a relative path is taken from the project folder, so the website and manage.py open the same file)
        'NAME': (BASE_DIR / os.getenv('DB_PATH')) if os.getenv('DB_PATH') else (BASE_DIR / 'db.sqlite3'),
        # the website and the background task write at the same time: wait instead of "database is locked"
        'OPTIONS': {'timeout': 20},
    }
}

# =============================================
# CACHE — shared by every process
# =============================================
# Live prices, candles, AI results and provider pauses live here. The default in-memory cache is private
# to each process: fine for one runserver on the laptop, but on a host the website runs several worker
# processes plus the background task, and they must all see the same prices. A file cache is shared.
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.filebased.FileBasedCache',
        'LOCATION': os.getenv('CACHE_DIR', str(BASE_DIR / '.cache')),
        'TIMEOUT': 300,
        'OPTIONS': {'MAX_ENTRIES': 20000, 'CULL_FREQUENCY': 4},
    }
}


SIMPLE_JWT = {
    'TOKEN_OBTAIN_SERIALIZER': 'store.serializers.CustomTokenObtainPairSerializer',
}
# =============================================
# PASSWORD VALIDATION
# =============================================
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},  #
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},  #
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},  #
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},  #
]

# =============================================
# INTERNATIONALIZATION
# =============================================
LANGUAGE_CODE = 'en-us'  #
TIME_ZONE = 'Africa/Nairobi'  #
USE_I18N = True  #
USE_TZ = True  #

# =============================================
# STATIC & MEDIA FILES
# =============================================
STATIC_URL = '/static/'  #
STATIC_ROOT = BASE_DIR / 'staticfiles'      # python manage.py collectstatic → served by the host at /static/
STATICFILES_DIRS = [
    BASE_DIR / "store" / "static",  #
]

MEDIA_URL = '/media/'  #
MEDIA_ROOT = BASE_DIR / 'media'  #
# ID documents, selfies and payment proofs: NOT under /media/ (never served publicly); views check who asks
PRIVATE_MEDIA_ROOT = Path(os.getenv('PRIVATE_MEDIA_ROOT', str(BASE_DIR / 'private_media')))
FILE_UPLOAD_PERMISSIONS = 0o640
FILE_UPLOAD_DIRECTORY_PERMISSIONS = 0o750

# =============================================
# EMAIL BACKEND (FOR FORGOT PASSWORD)
# =============================================
EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'

# =============================================
# REST FRAMEWORK & JWT CONFIGURATION
# =============================================
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    )
}

# =============================================
# M-PESA CONFIGURATION
# =============================================
MPESA_CONSUMER_KEY = os.getenv('MPESA_CONSUMER_KEY', '')  #  in .env
MPESA_CONSUMER_SECRET = os.getenv('MPESA_CONSUMER_SECRET', '')  #  in .env
MPESA_PASSKEY = os.getenv('MPESA_PASSKEY', '')  #  in .env (your live Lipa Na M-Pesa passkey)
MPESA_SHORTCODE = os.getenv('MPESA_SHORTCODE', '')  #  in .env (your paybill / till)
MPESA_ENVIRONMENT = os.getenv('MPESA_ENVIRONMENT', 'production')  # live by default
MPESA_EXPRESS_SHORTCODE = os.getenv('MPESA_EXPRESS_SHORTCODE', '') or MPESA_SHORTCODE  #
if MPESA_ENVIRONMENT == 'production':  #
    MPESA_BASE_URL = 'https://api.safaricom.co.ke'  #
else:  #
    MPESA_BASE_URL = 'https://sandbox.safaricom.co.ke'  #

MPESA_CALLBACK_URL = os.getenv('MPESA_CALLBACK_URL', f'{SITE_URL}/account-operations/funding/payment-methods/deposit/mpesa-callback/')  #

# pawaPay (store/pawapay.py) sends the M-Pesa PIN prompt when PAWAPAY_API_TOKEN is set; it is used before Daraja.
# Callback URL to enter in the pawaPay Dashboard (Deposits): {SITE_URL}/api/pawapay/callback/
# Free Pro trial at signup: 0 = off (TRIAL_DAYS=7 in .env brings it back). Referral invite gifts are separate.
TRIAL_DAYS = int(os.getenv('TRIAL_DAYS', '0') or 0)
PAWAPAY_API_TOKEN = os.getenv('PAWAPAY_API_TOKEN', '')
PAWAPAY_ENV = os.getenv('PAWAPAY_ENV', 'sandbox').strip().lower()          # sandbox | live
PAWAPAY_PROVIDER = os.getenv('PAWAPAY_PROVIDER', 'MPESA_KEN')
# Daraja (Safaricom direct) for wallet deposits, plan payments and M-Pesa withdrawals; pawaPay deposits don't need it
MPESA_DEPOSITS_ENABLED = os.getenv('MPESA_DEPOSITS_ENABLED', '0') == '1'

# Pay-per-scan (store/scan_pay.py): on by itself once pawaPay or the Daraja keys are in .env; MPESA_SCANS_ENABLED=0 turns it off
MPESA_SCANS_ENABLED = os.getenv('MPESA_SCANS_ENABLED', '1' if (PAWAPAY_API_TOKEN or (MPESA_CONSUMER_KEY and MPESA_PASSKEY and MPESA_SHORTCODE)) else '0') == '1'
# packs as "scans:KES,…" e.g. "1:50,5:200,20:600"
SCAN_PACKS = os.getenv('SCAN_PACKS', '1:50,5:200,20:600')
SCAN_UNLOCK_HOURS = int(os.getenv('SCAN_UNLOCK_HOURS', '4'))

# =============================================
# LOGGING CONFIGURATION
# =============================================
LOGGING = {
    'version': 1,  #
    'disable_existing_loggers': False,  #
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',  #
        },
        'file': {
            'level': 'INFO',  #
            'class': 'logging.FileHandler',  #
            'filename': str(BASE_DIR / 'mpesa_debug.log'),  #
        },
    },
    'loggers': {
        # page errors (500s) always reach the server's error log, also with DEBUG off
        'django.request': {'handlers': ['console'], 'level': 'ERROR', 'propagate': False},
        'store': {
            'handlers': ['console', 'file'],  #
            'level': 'DEBUG' if DEBUG else 'INFO',  #
            'propagate': True,  #
        },
    },
}


EMAIL_BACKEND = 'store.mail_backend.GmailSMTPBackend'          # Django SMTP, real Gmail error messages
EMAIL_HOST = 'smtp.gmail.com'
EMAIL_PORT = int(os.getenv('EMAIL_PORT', '587'))                # 587 = STARTTLS, 465 = SSL
EMAIL_USE_SSL = os.getenv('EMAIL_USE_SSL', 'False').lower() in ('1', 'true', 'yes') or EMAIL_PORT == 465
EMAIL_USE_TLS = not EMAIL_USE_SSL and os.getenv('EMAIL_USE_TLS', 'True').lower() in ('1', 'true', 'yes')
EMAIL_TIMEOUT = 20
# Hosts that block mail ports (PythonAnywhere free): send over HTTPS with Brevo or SendGrid instead (store/mail_backend.py)
BREVO_API_KEY = os.getenv('BREVO_API_KEY', '')
SENDGRID_API_KEY = os.getenv('SENDGRID_API_KEY', '')
# or the site's own Gmail through the Gmail API (python manage.py gmail_auth gives the refresh token)
GMAIL_CLIENT_ID = os.getenv('GMAIL_CLIENT_ID', '')
GMAIL_CLIENT_SECRET = os.getenv('GMAIL_CLIENT_SECRET', '')
GMAIL_REFRESH_TOKEN = os.getenv('GMAIL_REFRESH_TOKEN', '')
if GMAIL_REFRESH_TOKEN or BREVO_API_KEY or SENDGRID_API_KEY:
    EMAIL_BACKEND = 'store.mail_backend.HttpEmailBackend'
EMAIL_HOST_USER = os.getenv('EMAIL_HOST_USER', 'patreoaix@gmail.com')
EMAIL_HOST_PASSWORD = os.getenv('EMAIL_HOST_PASSWORD', '').replace(' ', '')   # Gmail App Password, in .env only
DEFAULT_FROM_EMAIL = os.getenv('DEFAULT_FROM_EMAIL', f'PATREOAIX <{EMAIL_HOST_USER}>')
# the address customers see (legal pages, landing page, emails); Gmail above is only the sending login
NEWS_EMAIL_ENABLED = os.getenv('NEWS_EMAIL_ENABLED', 'True')       # NFP / CPI / FOMC emails to every user (store/news_email.py)
NEWS_EMAIL_KEYS = os.getenv('NEWS_EMAIL_KEYS', 'NFP,CPI,FOMC')
NEWS_EMAIL_DAILY_CAP = os.getenv('NEWS_EMAIL_DAILY_CAP', '450')    # Gmail allows ~500 a day from one account
SUPPORT_EMAIL = os.getenv('SUPPORT_EMAIL', '') or 'patreoaix@gmail.com'   # support inbox: emails, landing page, legal pages
ADMIN_EMAIL = os.getenv('ADMIN_EMAIL', '')            # where new support tickets are emailed (default: EMAIL_HOST_USER)
# Password reset (allauth): no "[example.com]" subject prefix, and no email to addresses without an account
ACCOUNT_EMAIL_SUBJECT_PREFIX = ''
ACCOUNT_EMAIL_UNKNOWN_ACCOUNTS = False
ACCOUNT_ADAPTER = 'store.account_adapter.PatreoaixAccountAdapter'   # every allauth email in the branded template

ADMIN_EMAIL = os.getenv('ADMIN_EMAIL', EMAIL_HOST_USER)

# Secret for /cron/<CRON_KEY>/ (a free scheduler calls it every 5 minutes to run the scanner + Telegram posts)
CRON_KEY = os.getenv('CRON_KEY', '')
# Search Console / Bing Webmaster verification codes (the content="…" value they give you), shown on the homepage
GOOGLE_SITE_VERIFICATION = os.getenv('GOOGLE_SITE_VERIFICATION', '')
BING_SITE_VERIFICATION = os.getenv('BING_SITE_VERIFICATION', '')
GOOGLE_VERIFICATION_FILES = os.getenv('GOOGLE_VERIFICATION_FILES', '')

# ── Telegram channel for AI signals (python manage.py telegram_test) ──
TELEGRAM_BOT_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN', '')        # from @BotFather
TELEGRAM_CHANNEL_ID = os.getenv('TELEGRAM_CHANNEL_ID', '')      # @yourchannel or -100… (bot must be an admin)
TELEGRAM_MIN_GRADE = os.getenv('TELEGRAM_MIN_GRADE', 'A')       # A or A+
TELEGRAM_ENABLED = os.getenv('TELEGRAM_ENABLED', 'True')
TELEGRAM_INVITE_URL = os.getenv('TELEGRAM_INVITE_URL', '')     # t.me link shown on the landing page and in posts
TELEGRAM_SCAN_POSTS = os.getenv('TELEGRAM_SCAN_POSTS', 'True')                 # a list of strong setups after each scan
TELEGRAM_SCAN_REPEAT_MINUTES = os.getenv('TELEGRAM_SCAN_REPEAT_MINUTES', '60')  # same list again after; 0 = every scan
# daily content plan (store/telegram_schedule.py); hours in TELEGRAM_TIMEZONE (default TIME_ZONE)
TELEGRAM_SCHEDULE = os.getenv('TELEGRAM_SCHEDULE', 'True')
TELEGRAM_TIMEZONE = os.getenv('TELEGRAM_TIMEZONE', '')
TELEGRAM_BRIEF_HOUR = os.getenv('TELEGRAM_BRIEF_HOUR', '8')        # morning brief
TELEGRAM_RECAP_HOUR = os.getenv('TELEGRAM_RECAP_HOUR', '22')       # daily results card
TELEGRAM_WEEKLY_DAY = os.getenv('TELEGRAM_WEEKLY_DAY', '6')        # weekly report: 0 = Monday … 6 = Sunday
TELEGRAM_PULSE_HOURS = os.getenv('TELEGRAM_PULSE_HOURS', '3')      # market pulse when quiet this long; 0 = off
TELEGRAM_NEWS_ALERTS = os.getenv('TELEGRAM_NEWS_ALERTS', 'True')   # before high-impact news + the result when out
TELEGRAM_NEWS_LEAD_MINUTES = os.getenv('TELEGRAM_NEWS_LEAD_MINUTES', '60,15')  # reminders this many minutes before
TELEGRAM_NEWS_IMPACT = os.getenv('TELEGRAM_NEWS_IMPACT', 'high')   # 'high' or 'high,medium'
TELEGRAM_WEEK_DAY = os.getenv('TELEGRAM_WEEK_DAY', '0')            # week-ahead calendar post: 0 = Monday
TELEGRAM_ACTIVE_HOURS = os.getenv('TELEGRAM_ACTIVE_HOURS', '0-24')  # pulse / coach posts; 0-24 = around the clock
TELEGRAM_COACH_UPDATES = os.getenv('TELEGRAM_COACH_UPDATES', 'True')  # WAIT / GET READY / ENTRY CONFIRMED posts
TELEGRAM_COACH_SYMBOLS = os.getenv('TELEGRAM_COACH_SYMBOLS', 'XAUUSD,EURUSD,GBPUSD,USDJPY,BTCUSD,USOIL')
TELEGRAM_COACH_MINUTES = os.getenv('TELEGRAM_COACH_MINUTES', '60')   # min gap per market (entries post at once)
TELEGRAM_COACH_DAILY = os.getenv('TELEGRAM_COACH_DAILY', '12')       # coach posts per day

# ── Automatic KYC (store/kyc_auto.py): Didit ID + selfie check; empty = manual upload reviewed by staff ──
DIDIT_API_KEY = os.getenv('DIDIT_API_KEY', '')
DIDIT_WORKFLOW_ID = os.getenv('DIDIT_WORKFLOW_ID', '')      # optional override; the KYC workflow is set in store/kyc_auto.py
DIDIT_WEBHOOK_SECRET = os.getenv('DIDIT_WEBHOOK_SECRET', '')

# ── TikTok: signal posters as photo posts (store/tiktok.py has the setup steps) ──
TIKTOK_CLIENT_KEY = os.getenv('TIKTOK_CLIENT_KEY', '')
TIKTOK_CLIENT_SECRET = os.getenv('TIKTOK_CLIENT_SECRET', '')
TIKTOK_ENABLED = os.getenv('TIKTOK_ENABLED', 'True')
TIKTOK_MIN_GRADE = os.getenv('TIKTOK_MIN_GRADE', 'A')            # A or A+
TIKTOK_DAILY_LIMIT = os.getenv('TIKTOK_DAILY_LIMIT', '10')       # posts per day (TikTok limits posting too)
TIKTOK_POST_RESULTS = os.getenv('TIKTOK_POST_RESULTS', 'True')   # also post the TARGET HIT / STOPPED OUT poster
# Facebook Page posting (store/facebook.py): app from developers.facebook.com, then Signal Posters → Connect Facebook
FACEBOOK_APP_ID = os.getenv('FACEBOOK_APP_ID', '')
FACEBOOK_APP_SECRET = os.getenv('FACEBOOK_APP_SECRET', '')
FACEBOOK_ENABLED = os.getenv('FACEBOOK_ENABLED', 'True')
FACEBOOK_MIN_GRADE = os.getenv('FACEBOOK_MIN_GRADE', 'A')
FACEBOOK_DAILY_LIMIT = os.getenv('FACEBOOK_DAILY_LIMIT', '8')
FACEBOOK_POST_RESULTS = os.getenv('FACEBOOK_POST_RESULTS', 'True')
FACEBOOK_GRAPH_VERSION = os.getenv('FACEBOOK_GRAPH_VERSION', 'v23.0')

LOGIN_URL = 'login'
LOGIN_REDIRECT_URL = 'dashboard'