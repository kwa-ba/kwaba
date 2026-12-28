"""
Django settings for Kwa-Ba project.
"""

import base64
import hashlib
import hmac
import os
from pathlib import Path
from dotenv import load_dotenv
from datetime import timedelta
from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured

from config.storage import r2_storage, r2_storage_prive

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent

def _env_bool(name: str, default: str) -> bool:
    return os.getenv(name, default).lower() in ('true', '1', 'yes')


def _env_list(name: str, default: str) -> list[str]:
    return [item.strip() for item in os.getenv(name, default).split(',') if item.strip()]


# Production by default: development enables DEBUG explicitly (server/.env)
DEBUG = _env_bool('DJANGO_DEBUG', 'False')

SECRET_KEY = os.getenv('DJANGO_SECRET_KEY', '')
if not SECRET_KEY:
    if not DEBUG:
        raise ImproperlyConfigured('DJANGO_SECRET_KEY est obligatoire hors développement (DJANGO_DEBUG=False).')
    SECRET_KEY = 'django-insecure-dev-only'

ALLOWED_HOSTS = _env_list('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1,0.0.0.0,backend')
# Render provides the public host name of the service
if os.getenv('RENDER_EXTERNAL_HOSTNAME'):
    ALLOWED_HOSTS.append(os.environ['RENDER_EXTERNAL_HOSTNAME'])


# Application definition

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.postgres',
    # Third-party
    'rest_framework',
    'corsheaders',
    'rest_framework_simplejwt',
    'rest_framework_simplejwt.token_blacklist',
    # Local
    'apps.users',
    'shared.notifications.apps.NotificationsConfig',
    'apps.hebergements.apps.HebergementsConfig',
    'apps.reservations.apps.ReservationsConfig',
    'apps.favoris.apps.FavorisConfig',
    'apps.avis.apps.AvisConfig',
    'apps.messaging.apps.MessagingConfig',
    'apps.paiements.apps.PaiementsConfig',
    'apps.transferts.apps.TransfertsConfig',
    'apps.voyages.apps.VoyagesConfig',
    'apps.concierge.apps.ConciergeConfig',
    'apps.give.apps.GiveConfig',
    'shared.securite.apps.SecuriteConfig',
    'shared.activity.apps.ActivityConfig',
    'apps.verifications.apps.VerificationsConfig',
    'apps.locations.apps.LocationsConfig',
    'apps.mobilite.apps.MobiliteConfig',
    'apps.documents.apps.DocumentsConfig',
    'apps.contrats.apps.ContratsConfig',
    'apps.experiences.apps.ExperiencesConfig',
    'apps.terrain.apps.TerrainConfig',
    'apps.correcteur.apps.CorrecteurConfig',
    'shared.export.apps.ExportConfig',
    'shared.language.apps.LanguageConfig',
    'apps.agenda.apps.AgendaConfig',
    'apps.finance.apps.FinanceConfig',
    'apps.evasion.apps.EvasionConfig',
    'apps.etablissements.apps.EtablissementsConfig',
    'apps.legal.apps.LegalConfig',
    'apps.billetterie.apps.BilletterieConfig',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    # Static files (admin) served by the application, without a web server in front of Gunicorn
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.common.CommonMiddleware',
    # Language of the answer from Accept-Language (ADR-046), before anything that may answer in it
    'shared.language.middleware.LanguageMiddleware',
    # Mobile app too old for the API: 426 (APP_MIN_VERSION)
    'shared.securite.app_version.AppVersionMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'OPTIONS': {
            # Emails in the language of their recipient: emails/en/… when English is active (ADR-046)
            'loaders': [('shared.language.templates.Loader', [
                'django.template.loaders.filesystem.Loader',
                'django.template.loaders.app_directories.Loader',
            ])],
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'


# Database - PostgreSQL via Docker

# No default password outside development: a forgotten variable must not open the database
POSTGRES_PASSWORD = os.getenv('POSTGRES_PASSWORD', '')
if not POSTGRES_PASSWORD:
    if not DEBUG:
        raise ImproperlyConfigured('POSTGRES_PASSWORD est obligatoire hors développement (DJANGO_DEBUG=False).')
    POSTGRES_PASSWORD = 'kwaba'

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.getenv('POSTGRES_DB', 'kwaba'),
        'USER': os.getenv('POSTGRES_USER', 'kwaba'),
        'PASSWORD': POSTGRES_PASSWORD,
        'HOST': os.getenv('POSTGRES_HOST', 'db'),
        'PORT': os.getenv('POSTGRES_PORT', '5432'),
    }
}


# Password validation

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
    {'NAME': 'shared.securite.pwned_passwords.PwnedPasswordValidator'},
]


# Internationalization

LANGUAGE_CODE = 'fr-fr'
# Languages of Django's and DRF's own messages; ours come from shared/language (ADR-046)
LANGUAGES = [('fr', 'Français'), ('en', 'English')]
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True


# Static files

STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'

MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'mediafiles'

# Photos and avatars: local disk in development, Cloudflare R2 object storage (S3 API) as soon as R2_BUCKET
# is set. The disk of Render containers is ephemeral: without R2, photos disappear at redeploy.
STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'whitenoise.storage.CompressedStaticFilesStorage'},
}
if (_r2 := r2_storage(os.environ)) is not None:
    STORAGES['default'] = _r2

# Private documents (hosts' identity documents, photos of verification visits): never served directly,
# only read by the API after checking the role. Private R2 bucket in production, otherwise a folder outside MEDIA_ROOT.
PRIVE_ROOT = Path(os.getenv('PRIVE_ROOT', BASE_DIR / 'prive'))
STORAGES['prive'] = r2_storage_prive(os.environ) or {
    'BACKEND': 'django.core.files.storage.FileSystemStorage',
    'OPTIONS': {'location': PRIVE_ROOT, 'base_url': None},
}


# Default primary key field type

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
AUTH_USER_MODEL = 'users.UserModel'


# Django REST Framework

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'apps.users.infrastructure.http.authentication.AuthentificationJWT',
    ],
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 20,
    'COERCE_DECIMAL_TO_STRING': False,
    # Throttles per scope (applied only to the views that declare them)
    # Client address behind the trusted proxies (see NUM_PROXIES): used by the DRF throttles
    'NUM_PROXIES': None,
    'DEFAULT_THROTTLE_RATES': {
        # iCal calendars added or read on demand (ADR-051, lot 4): each one fetches another platform
        'ical_synchro': '30/hour',
        'messaging_conversation_create': '10/hour',
        'messaging_moderation_check': '60/minute',
        'messaging_report': '20/hour',
        'messaging_message_send': '30/min',
        'hebergement_photo_upload': '120/hour',
        'concierge_conversation': '30/hour',
        'verification_piece': '20/hour',
        'reclamation': '5/hour',
        'reservation_creation': '20/hour',
        'paiement_tiers': '30/hour',
        # Reading a pasted position can follow a Google Maps short link (request to Google)
        'verification_position': '120/hour',
        # Spelling checker of the listings: one check about a second after the host stops typing
        'correcteur': '600/hour',
        'agenda_feed': '120/hour',
        'agenda_booking': '30/hour',
    },
}

# Number of trusted proxies in front of the API (Render, nginx…): the client address is the one added by the
# last of them in X-Forwarded-For. 0: address of the connection (an X-Forwarded-For sent by the client is
# ignored, so it cannot get around the rate limits).
NUM_PROXIES = int(os.getenv('DJANGO_NUM_PROXIES', '0'))
REST_FRAMEWORK['NUM_PROXIES'] = NUM_PROXIES

# Absolute addresses (uploaded photos) use the public host, not the internal name of the API: the Next.js proxy and
# nginx both set this header, and nginx replaces whatever a visitor sends. ALLOWED_HOSTS still applies to it.
USE_X_FORWARDED_HOST = True

# Rate and attempt limits (sign-in, sign-up, codes, administration…). Can be disabled for a load test
# only; always active in production.
LIMITES_ACTIVES = _env_bool('LIMITES_ACTIVES', 'True')


# Cache shared between processes (throttle counters), stored in PostgreSQL.
# The table is created by the messaging 0002 migration (createcachetable).

CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.db.DatabaseCache',
        'LOCATION': 'django_cache',
    }
}


# Messagerie (voir documentation/modules/messaging.md)

MESSAGING = {
    'EMAIL_DELAY_SECONDS': int(os.getenv('MESSAGING_EMAIL_DELAY_SECONDS', '60')),
    'EMAIL_HOURLY_CAP': int(os.getenv('MESSAGING_EMAIL_HOURLY_CAP', '5')),
    'OUTBOX_RETENTION_DAYS': int(os.getenv('MESSAGING_OUTBOX_RETENTION_DAYS', '7')),
    'RELAY_INTERVAL_SECONDS': int(os.getenv('MESSAGING_RELAY_INTERVAL_SECONDS', '10')),
}

MODERATION = {
    'MODE': os.getenv('MODERATION_MODE', 'observe'),
    'WINDOW_DAYS': int(os.getenv('MODERATION_WINDOW_DAYS', '30')),
    'WARNING_THRESHOLD': int(os.getenv('MODERATION_WARNING_THRESHOLD', '3')),
    'SUSPENSION_THRESHOLD': int(os.getenv('MODERATION_SUSPENSION_THRESHOLD', '5')),
    'FIRST_SUSPENSION_HOURS': int(os.getenv('MODERATION_FIRST_SUSPENSION_HOURS', '24')),
    'SECOND_SUSPENSION_DAYS': int(os.getenv('MODERATION_SECOND_SUSPENSION_DAYS', '7')),
    'REFUSAL_ALERT_THRESHOLD': int(os.getenv('MODERATION_REFUSAL_ALERT_THRESHOLD', '3')),
    'ABUSIVE_REPORTER_THRESHOLD': int(os.getenv('MODERATION_ABUSIVE_REPORTER_THRESHOLD', '3')),
    'CONTEST_DAYS': int(os.getenv('MODERATION_CONTEST_DAYS', '14')),
    'CONTEXT_MESSAGES': int(os.getenv('MODERATION_CONTEXT_MESSAGES', '10')),
    'CONTEXT_DAYS': int(os.getenv('MODERATION_CONTEXT_DAYS', '7')),
    'REFUSAL_EXCERPT_RETENTION_DAYS': int(os.getenv('MODERATION_REFUSAL_EXCERPT_RETENTION_DAYS', '90')),
    'REJECTED_REPORT_RETENTION_DAYS': int(os.getenv('MODERATION_REJECTED_REPORT_RETENTION_DAYS', '90')),
    'CONFIRMED_REPORT_RETENTION_DAYS': int(os.getenv('MODERATION_CONFIRMED_REPORT_RETENTION_DAYS', '365')),
    'SANCTION_RETENTION_DAYS': int(os.getenv('MODERATION_SANCTION_RETENTION_DAYS', '730')),
    'REPORTER_COUNTER_RETENTION_DAYS': int(os.getenv('MODERATION_REPORTER_COUNTER_RETENTION_DAYS', '365')),
}

# Online payment (FedaPay). Without a FedaPay or PayPal key, online payment is disabled:
# bookings are then confirmed immediately, without collecting money.
FEDAPAY = {
    'SECRET_KEY': os.getenv('FEDAPAY_SECRET_KEY', ''),
    'ENV': os.getenv('FEDAPAY_ENV', 'sandbox'),  # sandbox | live
    # Required outside development: without it, webhooks are refused (see paiements.webhook_views)
    'WEBHOOK_SECRET': os.getenv('FEDAPAY_WEBHOOK_SECRET', ''),
    # Time during which the dates stay held while waiting for the payment
    'EXPIRATION_MINUTES': int(os.getenv('PAIEMENT_EXPIRATION_MINUTES', '30')),
}

# Without FedaPay or PayPal configured, a booking can only be confirmed without payment in development:
# in production, it is refused ("payment temporarily unavailable") instead of being confirmed for free.
PAIEMENT_HORS_LIGNE = _env_bool('PAIEMENT_HORS_LIGNE', str(DEBUG))

# Pre-launch mode: listings hidden from the public, no booking or payment until the opening (config/prelancement.py)
PRELANCEMENT = _env_bool('PRELANCEMENT', 'False')

# Semoa (CashPay), the main provider (ADR-084). MODE is the switch: off by default, sandbox in the preprod, live in
# production. The address has no default: paiements.checks stops the deployment if a setting is missing or contradicts
# the mode. API_KEY only checks the signature of the notifications.
SEMOA = {
    'MODE': os.getenv('SEMOA_MODE', 'off').strip().lower(),
    'API_URL': os.getenv('SEMOA_API_URL', '').strip().rstrip('/'),
    'CLIENT_ID': os.getenv('SEMOA_CLIENT_ID', ''),
    'CLIENT_SECRET': os.getenv('SEMOA_CLIENT_SECRET', ''),
    'USERNAME': os.getenv('SEMOA_USERNAME', ''),
    'PASSWORD': os.getenv('SEMOA_PASSWORD', ''),
    'API_KEY': os.getenv('SEMOA_API_KEY', ''),
}

# PayPal (payment in euros). Without credentials, PayPal is not offered.
# Payouts to hosts always go through FedaPay.
PAYPAL = {
    'CLIENT_ID': os.getenv('PAYPAL_CLIENT_ID', ''),
    'CLIENT_SECRET': os.getenv('PAYPAL_CLIENT_SECRET', ''),
    'ENV': os.getenv('PAYPAL_ENV', 'sandbox'),  # sandbox | live
}

# Frontend URL, used in the email links
FRONTEND_URL = os.getenv('FRONTEND_URL', 'http://localhost:3000')
# Tickets in Apple Wallet and Google Wallet (ADR-081). Without its keys, a wallet is not offered. Files in base64:
# certificate, key and Apple's intermediate certificate (WWDR) in PEM, JSON key of the Google service account.
WALLET = {
    'APPLE_PASS_TYPE': os.getenv('APPLE_WALLET_PASS_TYPE', ''),
    'APPLE_TEAM': os.getenv('APPLE_WALLET_TEAM', ''),
    'APPLE_CERTIFICATE': os.getenv('APPLE_WALLET_CERTIFICATE', ''),
    'APPLE_KEY': os.getenv('APPLE_WALLET_KEY', ''),
    'APPLE_WWDR': os.getenv('APPLE_WALLET_WWDR', ''),
    'GOOGLE_ISSUER': os.getenv('GOOGLE_WALLET_ISSUER', ''),
    'GOOGLE_ACCOUNT': os.getenv('GOOGLE_WALLET_ACCOUNT', ''),
}
# Scheme of the mobile app the payment pages send back to (ADR-041): kwaba, or kwaba-preprod on the preprod
MOBILE_APP_SCHEME = os.getenv('MOBILE_APP_SCHEME', 'kwaba')
# Expo push service (ADR-042): only needed once "enhanced push security" is on in the Expo project
EXPO_ACCESS_TOKEN = os.getenv('EXPO_ACCESS_TOKEN', '')
# Oldest version of the mobile app the API still serves ("0.2.0"); empty: every version
APP_MIN_VERSION = os.getenv('APP_MIN_VERSION', '').strip()
# Pause between two emails sent by the payments worker (limit of test SMTPs like Mailtrap)
PAIEMENTS_PAUSE_EMAIL = float(os.getenv('PAIEMENTS_PAUSE_EMAIL', '1'))

# AI Concierge (Gemini, Google's Interactions API). Without a key, the Concierge is disabled.
CONCIERGE = {
    'API_KEY': os.getenv('GEMINI_API_KEY', ''),
    'MODELE': os.getenv('CONCIERGE_MODELE', 'gemini-3.8-flash'),
    # Models tried in turn when the main one is overloaded or unavailable at Google (5xx, after the SDK's retry),
    # before any text was sent: a Flash model of the previous generation, then Flash-Lite. Empty: no fallback
    'MODELES_SECOURS': _env_list('CONCIERGE_MODELES_SECOURS', 'gemini-3.6-flash,gemini-3.5-flash-lite'),
    # Model thinking depth: minimal | low | medium | high (low = fast answers)
    'REFLEXION': os.getenv('CONCIERGE_REFLEXION', 'low'),
    'RECHERCHE_WEB': os.getenv('CONCIERGE_RECHERCHE_WEB', 'True').lower() in ('true', '1', 'yes'),
    # Limits per user (API cost)
    'MAX_PAR_HEURE': int(os.getenv('CONCIERGE_MAX_PAR_HEURE', '20')),
    'MAX_PAR_JOUR': int(os.getenv('CONCIERGE_MAX_PAR_JOUR', '60')),
}

# Spelling and grammar checker of the listings (apps/correcteur): LanguageTool in a container on the internal network,
# the text never leaves the server. Empty URL: checker disabled (no underlined mistake, the forms work as before).
CORRECTEUR = {
    'URL': os.getenv('CORRECTEUR_URL', 'http://languagetool:8010'),
    # Seconds LanguageTool may take to answer; beyond that the form goes on without the check
    'DELAI': float(os.getenv('CORRECTEUR_DELAI', '3')),
}

# Support contact given to travellers (airport transfers…)
ASSISTANCE_CONTACT = os.getenv('ASSISTANCE_CONTACT', 'info@kwa-ba.com')
# Kwa-Ba phone numbers (E.164, comma-separated), shown with the number of the company sheet of the back-office on the
# site, in the emails and in the contracts (config/site.py, telephones_contact); the first one is also the WhatsApp
ASSISTANCE_TELEPHONES = [n.strip() for n in os.getenv('ASSISTANCE_TELEPHONES', '+22873187171').split(',') if n.strip()]

# Module switches (config/site.py): hidden at launch. To switch one back on, set its MODULE_… variable
# to True in the API environment and restart the API: no code deployment is needed.
MODULES = {nom: _env_bool(f'MODULE_{nom.upper()}', 'False') for nom in (
    'experiences', 'together', 'give', 'concierge', 'location_sans_chauffeur', 'paiements_non_ouverts', 'assistant_hote',
    'evasion', 'etablissements', 'billetterie',
    # Orders of the ticketing: opened only once the payment works, the pages can be shown before
    'billetterie_vente',
)}

# Legal notices expected after registration (empty: "to be completed" on the site). The RCCM and NIF
# entered in the back-office (Documents → Company information) are used while these variables are empty.
def _mention(nom: str) -> str:
    # A comment left on the line of an empty variable ("SOCIETE_NIF=   # …") may be read as its value:
    # it then counts as empty ("to be completed"), never displayed as is
    valeur = os.getenv(nom, '').strip()
    return '' if valeur.startswith('#') else valeur


MENTIONS_LEGALES = {
    'rccm': _mention('SOCIETE_RCCM'),
    'nif': _mention('SOCIETE_NIF'),
    'commerce_electronique': _mention('SOCIETE_COMMERCE_ELECTRONIQUE'),  # decree no. 2018-062/PR
    'ipdcp': _mention('SOCIETE_IPDCP'),  # declaration to the IPDCP
}
# Company not registered yet: "SAS en formation" on the site, until the RCCM
SOCIETE_EN_FORMATION = _env_bool('SOCIETE_EN_FORMATION', 'True')

# Google Analytics measurement ID (G-…). Empty: no audience measurement and no cookie banner (config/site.py)
GOOGLE_ANALYTICS_ID = _mention('GOOGLE_ANALYTICS_ID')

# Reply-to address of the sent emails (users' replies arrive in this mailbox)
EMAIL_REPLY_TO = os.getenv('EMAIL_REPLY_TO', '')

# Public URL of the API (links to the administration in the alerts)
BACKEND_URL = os.getenv('BACKEND_URL', 'http://localhost:8000')

# Hosts displayed images may come from (avatars, listing photos): the API itself (uploaded photos),
# the R2 public domain, Google avatars and the demo photos. A host starting with a dot
# covers its subdomains. IMAGES_HOTES adds hosts (separated by commas), to add as well to img-src in
# client/next.config.ts: the browser refuses any other host.
IMAGES_HOTES_AUTORISES = [
    h for h in {
        urlsplit(BACKEND_URL).hostname,
        os.getenv('R2_PUBLIC_DOMAIN', '').strip().lower() or None,
        os.getenv('RENDER_EXTERNAL_HOSTNAME') or None,
        '.googleusercontent.com',
        'images.unsplash.com',
        *_env_list('IMAGES_HOTES', ''),
        *(['localhost', '127.0.0.1', 'backend'] if DEBUG else []),
    } if h
]


# HTTPS in production: Render terminates TLS and passes X-Forwarded-Proto
SECURE_REDIRECT_EXEMPT = [r'^api/health/$']   # internal health probe, over HTTP
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = 'strict-origin-when-cross-origin'
SECURE_CROSS_ORIGIN_OPENER_POLICY = 'same-origin'
X_FRAME_OPTIONS = 'DENY'
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'
CSRF_COOKIE_SAMESITE = 'Lax'
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SECURE_SSL_REDIRECT = _env_bool('DJANGO_SECURE_SSL_REDIRECT', 'True')
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = int(os.getenv('DJANGO_SECURE_HSTS_SECONDS', str(60 * 60 * 24 * 365)))

# The API is served on a subdomain (onrender.com, then a team domain): HSTS must neither cover
# the other subdomains nor be preloaded in browsers, decisions to make at the domain level.
SILENCED_SYSTEM_CHECKS = ['security.W005', 'security.W021']


# CORS

CORS_ALLOWED_ORIGINS = _env_list('CORS_ALLOWED_ORIGINS', 'http://localhost:3000,http://127.0.0.1:3000')
# Name of the downloaded PDFs (vouchers, receipts, invoices), read by the site
CORS_EXPOSE_HEADERS = ['Content-Disposition']


# JWT signing key separate from SECRET_KEY (administration sessions, Django signatures):
# JWT_SIGNING_KEY if provided, otherwise a key derived from SECRET_KEY, specific to this use.
JWT_SIGNING_KEY = os.getenv('JWT_SIGNING_KEY') or hmac.new(
    SECRET_KEY.encode(), b'kwaba-jwt-signing-key', hashlib.sha256,
).hexdigest()

# Back-office two-factor authentication (ADR-028): a verification is valid this many hours, then asked again
TWO_FACTOR_VALIDITY_HOURS = int(os.getenv('TWO_FACTOR_VALIDITY_HOURS', '12'))
# A new payout number serves only after this delay (ADR-056): the holder has time to say "it was not me"
PAYOUT_CHANGE_DELAY_HOURS = int(os.getenv('PAYOUT_CHANGE_DELAY_HOURS', '48'))
# Name shown by the authenticator app: one per environment ("Kwa-Ba Prod", "Kwa-Ba Préprod"), so that an admin with
# an account on each one tells their codes apart
TWO_FACTOR_ISSUER = os.getenv('TWO_FACTOR_ISSUER', 'Kwa-Ba Dev')
# Fernet key of the TOTP secrets stored in the database. Set it apart in production: derived from SECRET_KEY otherwise,
# so changing SECRET_KEY would make every secret unreadable (each admin would then be reset).
TWO_FACTOR_ENCRYPTION_KEY = os.getenv('TWO_FACTOR_ENCRYPTION_KEY') or base64.urlsafe_b64encode(hmac.new(
    SECRET_KEY.encode(), b'kwaba-two-factor-key', hashlib.sha256,
).digest()).decode()

SIMPLE_JWT = {
    'SIGNING_KEY': JWT_SIGNING_KEY,
    # Short lifetime: NextAuth renews the access token automatically; a stolen token is useful for a short time
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=15),
    # Each renewal (rotation) starts again for this duration. The site session itself closes 5 min after
    # leaving the site (NextAuth session.maxAge, client/src/auth.ts): the refresh token is no longer
    # usable afterwards, this duration only bounds a token that would have leaked
    'REFRESH_TOKEN_LIFETIME': timedelta(days=int(os.getenv('JWT_REFRESH_DAYS', '1'))),
    'ROTATE_REFRESH_TOKENS': True,
    # The old refresh token is blacklisted at every rotation (cleanup: manage.py flushexpiredtokens)
    'BLACKLIST_AFTER_ROTATION': True,
    # Tokens carry a fingerprint of the password: changing it invalidates every access token issued before
    'CHECK_REVOKE_TOKEN': True,
}
# Sessions of the mobile app (ADR-043): 60 days, starting again at every renewal
MOBILE_REFRESH_DAYS = int(os.getenv('MOBILE_REFRESH_DAYS', '60'))

# Google sign-in: Kwa-Ba's OAuth client ID(s) (separated by commas). A Google token issued for another
# application is refused; without a configured ID, Google sign-in is disabled.
GOOGLE_CLIENT_IDS = _env_list('GOOGLE_CLIENT_ID', '')

# Sign in with Apple (ADR-045): identifiers of the app allowed as audience of Apple's identity tokens (com.kwaba.app,
# com.kwaba.app.preprod), separated by commas; empty: Apple sign-in disabled.
APPLE_CLIENT_IDS = _env_list('APPLE_CLIENT_ID', '')
# "Sign in with Apple" key of the Apple Developer account, to revoke a person's Apple tokens when they delete their
# account (required by Apple). Without them, sign-in works but nothing can be revoked.
APPLE_TEAM_ID = os.getenv('APPLE_TEAM_ID', '')
APPLE_KEY_ID = os.getenv('APPLE_KEY_ID', '')
# Content of the .p8 file; "\\n" accepted for the line breaks of an environment variable
APPLE_PRIVATE_KEY = os.getenv('APPLE_PRIVATE_KEY', '').replace('\\n', '\n')
# Fernet key of the Apple refresh tokens stored in the database; derived from SECRET_KEY like the two-factor one
APPLE_TOKEN_ENCRYPTION_KEY = os.getenv('APPLE_TOKEN_ENCRYPTION_KEY') or base64.urlsafe_b64encode(hmac.new(
    SECRET_KEY.encode(), b'kwaba-apple-token-key', hashlib.sha256,
).digest()).decode()

# Cloudflare Turnstile captcha at sign-in and sign-up ("I am human" box). Keys created in the
# Cloudflare dashboard (Turnstile), without hosting the domain at Cloudflare. Without a secret key: disabled.
TURNSTILE_SITE_KEY = os.getenv('TURNSTILE_SITE_KEY', '')
TURNSTILE_SECRET_KEY = os.getenv('TURNSTILE_SECRET_KEY', '')
# Leaked passwords (ADR-052): k-anonymity range API. Empty: no check
PWNED_PASSWORDS_URL = os.getenv('PWNED_PASSWORDS_URL', 'https://api.pwnedpasswords.com/range/')

# Delay during which a refresh token that was just renewed still returns the same new pair.
# NextAuth renews the same token in parallel when a page loads: without this delay, only the first
# call would succeed and the others would sign the user out.
JWT_REFRESH_GRACE_SECONDS = int(os.getenv('JWT_REFRESH_GRACE_SECONDS', '60'))

# Email (so the provider can be changed at any time)
EMAIL_BACKEND = os.getenv(
    "EMAIL_BACKEND",
    "django.core.mail.backends.smtp.EmailBackend",
)
EMAIL_HOST = os.getenv("EMAIL_HOST", "smtp.gmail.com")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")

EMAIL_USE_TLS = os.getenv("EMAIL_USE_TLS", "True").lower() in ("true", "1", "yes")
EMAIL_USE_SSL = os.getenv("EMAIL_USE_SSL", "False").lower() in ("true", "1", "yes")

DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", EMAIL_HOST_USER)
SERVER_EMAIL = os.getenv("SERVER_EMAIL", DEFAULT_FROM_EMAIL)
EMAIL_TIMEOUT = int(os.getenv("EMAIL_TIMEOUT", "20"))


# Recipients of the error alerts (ADMINS="Name <email>, ..." or emails separated by commas)
ADMINS = [('', email) for email in _env_list('ADMINS', '')]

# Django administration: configurable path (avoids the bots targeting /admin/)
ADMIN_URL = os.getenv('DJANGO_ADMIN_URL', 'admin/').strip('/') + '/'

# Logging: shows the INFO logs of the business modules (apps.*) in the container output
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'simple': {'format': '[{levelname}] {name}: {message}', 'style': '{'},
    },
    'filters': {
        'require_debug_false': {'()': 'django.utils.log.RequireDebugFalse'},
        'sans_sonde_de_sante': {'()': 'config.log_filters.SansSondeDeSante'},
    },
    'handlers': {
        'console': {'class': 'logging.StreamHandler', 'formatter': 'simple'},
        # 500 errors emailed to the ADMINS (production only), without the local variables
        'mail_admins': {
            'class': 'django.utils.log.AdminEmailHandler',
            'filters': ['require_debug_false', 'sans_sonde_de_sante'],
            'include_html': False,
        },
    },
    'loggers': {
        'apps': {'handlers': ['console'], 'level': 'INFO'},
        'django.request': {'handlers': ['console', 'mail_admins'], 'level': 'ERROR', 'propagate': False},
        'django.security': {'handlers': ['console', 'mail_admins'], 'level': 'WARNING', 'propagate': False},
        # Refused form without CSRF token, unknown Host: robots trying known flaws at random, already blocked.
        # Kept in the logs only, so the alert emails are left for real errors
        'django.security.csrf': {'handlers': ['console'], 'level': 'WARNING', 'propagate': False},
        'django.security.DisallowedHost': {'handlers': ['console'], 'level': 'WARNING', 'propagate': False},
    },
}

