"""Flexoryn AI settings. Everything sensitive comes from environment variables (see .env.example)."""
import os
from datetime import timedelta
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / '.env')
# Email and text-message logins live in their own file so they can be dropped in without touching .env. It wins over .env.
load_dotenv(BASE_DIR / 'messaging.env', override=True)


def env(name, default=''):
    return os.environ.get(name, default)


def env_bool(name, default=False):
    return env(name, str(default)).strip().lower() in ('1', 'true', 'yes', 'on')


def env_list(name, default=''):
    return [x.strip() for x in env(name, default).split(',') if x.strip()]


DEBUG = env_bool('DJANGO_DEBUG', False)
SECRET_KEY = env('DJANGO_SECRET_KEY')
if not SECRET_KEY:
    if DEBUG:
        SECRET_KEY = 'insecure-development-key-do-not-use-in-production'
    else:
        raise ImproperlyConfigured('DJANGO_SECRET_KEY must be set when DJANGO_DEBUG is false.')
if not DEBUG and (len(SECRET_KEY) < 32 or SECRET_KEY.lower().startswith(('change-me', 'insecure', 'secret', 'changeme'))) \
        and not env_bool('ALLOW_WEAK_SECRET_KEY_FOR_TESTS', False):
    # Copying .env.example unchanged would otherwise put a publicly known signing key into production.
    raise ImproperlyConfigured('DJANGO_SECRET_KEY is a placeholder or shorter than 32 characters. Generate one with: '
                               'python -c "import secrets;print(secrets.token_urlsafe(50))"')
ALLOWED_HOSTS = env_list('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1,testserver')

INSTALLED_APPS = [
    'django.contrib.admin', 'django.contrib.auth', 'django.contrib.contenttypes',
    'django.contrib.sessions', 'django.contrib.messages', 'django.contrib.staticfiles',
    'rest_framework', 'rest_framework_simplejwt.token_blacklist', 'corsheaders',
    'django_filters', 'drf_spectacular',
    'apps.core', 'apps.accounts', 'apps.audit', 'apps.notifications', 'apps.memberships',
    'apps.equipment', 'apps.maintenance', 'apps.workouts', 'apps.ai', 'apps.analytics', 'apps.attendance', 'apps.wellness', 'apps.support', 'apps.chat', 'apps.homeworkout',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'apps.core.middleware.PendingMigrationsMiddleware',
]
ROOT_URLCONF = 'fitnexa.urls'
WSGI_APPLICATION = 'fitnexa.wsgi.application'
TEMPLATES = [{
    'BACKEND': 'django.template.backends.django.DjangoTemplates', 'DIRS': [], 'APP_DIRS': True,
    'OPTIONS': {'context_processors': [
        'django.template.context_processors.request', 'django.contrib.auth.context_processors.auth',
        'django.contrib.messages.context_processors.messages']},
}]

# ---- Database: PostgreSQL ----
def _database_from_url(url):
    """Hosts such as Render, Railway, Fly and Heroku hand over one DATABASE_URL (a postgres address holding user, password, host, port and database name)."""
    from urllib.parse import unquote, urlparse
    u = urlparse(url)
    if u.scheme not in ('postgres', 'postgresql'):
        raise ImproperlyConfigured('DATABASE_URL must start with postgres:// or postgresql://')
    return {
        'ENGINE': 'django.db.backends.postgresql', 'NAME': u.path.lstrip('/'), 'USER': unquote(u.username or ''),
        'PASSWORD': unquote(u.password or ''), 'HOST': u.hostname or '', 'PORT': str(u.port or 5432),
        'CONN_MAX_AGE': 0 if DEBUG else 60,
        'TEST': {'CHARSET': 'UTF8', 'TEMPLATE': 'template0'},
        'OPTIONS': {'sslmode': env('DB_SSLMODE', 'require' if not DEBUG else 'prefer')},
    }


if env('DATABASE_URL'):
    DATABASES = {'default': _database_from_url(env('DATABASE_URL'))}
elif env_bool('USE_SQLITE', False):
    DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': BASE_DIR / 'db.sqlite3'}}
else:
    DATABASES = {'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': env('DB_NAME', 'fitnexa'), 'USER': env('DB_USER', 'fitnexa'),
        'PASSWORD': env('DB_PASSWORD'), 'HOST': env('DB_HOST', '127.0.0.1'), 'PORT': env('DB_PORT', '5432'),
        # The development server opens a new thread per request; keeping each thread's connection for 60 s used up every database slot
        # under heavy load (found by fuzzing). Persistent connections are for the production server only.
        'CONN_MAX_AGE': 0 if DEBUG else 60,
        'TEST': {'CHARSET': 'UTF8', 'TEMPLATE': 'template0'},  # rupee signs and arrows appear in messages and JSON, so UTF-8 is required
        'OPTIONS': {'sslmode': env('DB_SSLMODE', 'require' if not DEBUG else 'prefer')},
    }}

AUTH_USER_MODEL = 'accounts.User'
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator', 'OPTIONS': {'min_length': 8}},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]
PASSWORD_HASHERS = ['django.contrib.auth.hashers.PBKDF2PasswordHasher']  # salted PBKDF2-SHA256, never plain text

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Asia/Kolkata'
USE_I18N = True
USE_TZ = True
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# ---- Static and media (Azure Blob Storage when a connection string is set) ----
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
MEDIA_URL = '/media/'
MEDIA_ROOT = Path(env('MEDIA_ROOT', str(BASE_DIR / 'media')))   # point this at a persistent disk in production
PRIVATE_MEDIA_ROOT = Path(env('PRIVATE_MEDIA_ROOT', str(BASE_DIR / 'private_media')))   # progress photos: never served as static files
AZURE_CONNECTION = env('AZURE_STORAGE_CONNECTION_STRING')
if AZURE_CONNECTION:
    STORAGES = {
        'default': {'BACKEND': 'storages.backends.azure_storage.AzureStorage', 'OPTIONS': {
            'connection_string': AZURE_CONNECTION, 'azure_container': env('AZURE_STORAGE_CONTAINER', 'fitnexa-media'),
            'overwrite_files': False}},
        'staticfiles': {'BACKEND': 'whitenoise.storage.CompressedManifestStaticFilesStorage'},
    }
else:
    STORAGES = {
        'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
        'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage' if DEBUG
                        else 'whitenoise.storage.CompressedStaticFilesStorage'},
    }
# The built web app. The Docker image sets FRONTEND_DIST so Django serves the site and the API from one address.
FRONTEND_DIST = env('FRONTEND_DIST')
if FRONTEND_DIST and (Path(FRONTEND_DIST) / 'index.html').is_file():
    WHITENOISE_ROOT = FRONTEND_DIST                                   # icons, manifest and /assets/ are served straight from the build
    WHITENOISE_MIMETYPES = {'.webmanifest': 'application/manifest+json', '.wasm': 'application/wasm'}
    WHITENOISE_INDEX_FILE = False                                     # index.html is answered by apps/core/spa.py with no-cache headers
    WHITENOISE_IMMUTABLE_FILE_TEST = lambda path, url: url.startswith('/assets/')   # Vite fingerprints everything in /assets/
# Equipment photos are not private. Without Blob Storage they live on the server's disk, so Django serves /media/ itself.
SERVE_MEDIA = env_bool('SERVE_MEDIA', not AZURE_CONNECTION)
UPLOAD_IMAGE_MAX_BYTES = 5 * 1024 * 1024
UPLOAD_VIDEO_MAX_BYTES = 25 * 1024 * 1024
UPLOAD_DOCUMENT_MAX_BYTES = 10 * 1024 * 1024
DATA_UPLOAD_MAX_MEMORY_SIZE = 12 * 1024 * 1024

# ---- REST framework and JWT ----
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': ['rest_framework_simplejwt.authentication.JWTAuthentication'],
    'DEFAULT_PERMISSION_CLASSES': ['rest_framework.permissions.IsAuthenticated'],
    'DEFAULT_PAGINATION_CLASS': 'apps.core.pagination.StandardPagination',
    'DEFAULT_FILTER_BACKENDS': ['django_filters.rest_framework.DjangoFilterBackend',
                                'rest_framework.filters.SearchFilter', 'rest_framework.filters.OrderingFilter'],
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
    'DEFAULT_THROTTLE_CLASSES': ['rest_framework.throttling.AnonRateThrottle',
                                 'rest_framework.throttling.UserRateThrottle',
                                 'rest_framework.throttling.ScopedRateThrottle'],
    'DEFAULT_THROTTLE_RATES': {
        'anon': env('THROTTLE_ANON', '120/min'), 'user': env('THROTTLE_USER', '600/min'),
        'login': env('THROTTLE_LOGIN', '10/min'), 'register': env('THROTTLE_REGISTER', '6/min'),
        'payments': env('THROTTLE_PAYMENTS', '20/min'), 'ai': env('THROTTLE_AI', '20/min'),
        'public': env('THROTTLE_PUBLIC', '60/min'), 'scan_code': env('THROTTLE_SCAN_CODE', '40/min'), 'upload': env('THROTTLE_UPLOAD', '30/min'), 'chat': env('THROTTLE_CHAT', '30/min'), 'home_workout': env('THROTTLE_HOME_WORKOUT', '30/min'),
        'webhook': env('THROTTLE_WEBHOOK', '120/min'), 'otp': env('THROTTLE_OTP', '30/min'),
    },
    'EXCEPTION_HANDLER': 'apps.core.exceptions.api_exception_handler',
}
SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=int(env('JWT_ACCESS_MINUTES', '15'))),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=int(env('JWT_REFRESH_DAYS', '7'))),
    'ROTATE_REFRESH_TOKENS': True, 'BLACKLIST_AFTER_ROTATION': True, 'UPDATE_LAST_LOGIN': True,
    'AUTH_HEADER_TYPES': ('Bearer',),
}
SPECTACULAR_SETTINGS = {
    'TITLE': 'Flexoryn AI API', 'VERSION': '1.0.0', 'SERVE_INCLUDE_SCHEMA': False,
    'DESCRIPTION': 'REST API for Flexoryn AI: gym management, attendance, nutrition, support, QR-based equipment reporting and explainable rule-based maintenance risk.',
    'COMPONENT_SPLIT_REQUEST': True,
    'ENUM_NAME_OVERRIDES': {
        'LevelEnum': 'apps.core.enums.LEVEL', 'EquipmentStatusEnum': 'apps.core.enums.EQUIPMENT_STATUS', 'EquipmentTypeEnum': 'apps.core.enums.EQUIPMENT_TYPE',
        'ExerciseEquipmentTypeEnum': 'apps.core.enums.EXERCISE_EQUIPMENT_TYPE', 'FaultCategoryEnum': 'apps.core.enums.FAULT_CATEGORY', 'PriorityEnum': 'apps.core.enums.PRIORITY',
        'RoleEnum': 'apps.accounts.models.Role', 'OtpChannelEnum': 'apps.accounts.models.OneTimeCode.Channel',
        'RiskLevelEnum': 'apps.core.enums.RISK_LEVEL', 'TaskStatusEnum': 'apps.core.enums.TASK_STATUS', 'ComplaintStatusEnum': 'apps.core.enums.COMPLAINT_STATUS',
        'PaymentStatusEnum': 'apps.core.enums.PAYMENT_STATUS', 'MembershipStatusEnum': 'apps.core.enums.MEMBERSHIP_STATUS', 'WorkoutPlanStatusEnum': 'apps.core.enums.PLAN_STATUS',
        'AdaptationStatusEnum': 'apps.core.enums.ADAPTATION_STATUS', 'HomeWorkoutSourceEnum': 'apps.homeworkout.models.SOURCES', 'HomeWorkoutStatusEnum': 'apps.homeworkout.models.STATUSES', 'SessionStatusEnum': 'apps.core.enums.SESSION_STATUS',
        'SupportStatusEnum': 'apps.support.models.STATUSES', 'SupportPriorityEnum': 'apps.support.models.PRIORITIES', 'SupportCategoryEnum': 'apps.support.models.CATEGORIES',
    },
}

# ---- CORS, CSRF and transport security ----
CORS_ALLOWED_ORIGINS = env_list('CORS_ALLOWED_ORIGINS', 'http://localhost:5173')
# The Android app runs its pages from https://localhost inside the phone's WebView, so that origin must be allowed to call the API.
# Only the app itself can present this origin in a browser. Set ALLOW_ANDROID_APP=false if you do not ship the app.
if env_bool('ALLOW_ANDROID_APP', True):
    CORS_ALLOWED_ORIGINS += [o for o in ('https://localhost', 'http://localhost', 'capacitor://localhost') if o not in CORS_ALLOWED_ORIGINS]
CSRF_TRUSTED_ORIGINS = env_list('CSRF_TRUSTED_ORIGINS', 'http://localhost:5173')
FRONTEND_BASE_URL = env('FRONTEND_BASE_URL', 'http://localhost:5173').rstrip('/')
if not DEBUG:
    SECURE_SSL_REDIRECT = env_bool('SECURE_SSL_REDIRECT', True)
    SECURE_REDIRECT_EXEMPT = [r'^api/health/$']      # the host's own health check talks plain http inside the private network
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')  # Azure App Service terminates TLS
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'

CACHES = {'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache', 'LOCATION': 'fitnexa'}}

# ---- Integrations (all keys from the environment, never in code) ----
GEMINI_API_KEY = env('GEMINI_API_KEY')
GEMINI_MODEL = env('GEMINI_MODEL', 'gemini-2.5-flash')
GEMINI_TIMEOUT_SECONDS = int(env('GEMINI_TIMEOUT_SECONDS', '15'))
RAZORPAY_KEY_ID = env('RAZORPAY_KEY_ID')
RAZORPAY_KEY_SECRET = env('RAZORPAY_KEY_SECRET')
RAZORPAY_WEBHOOK_SECRET = env('RAZORPAY_WEBHOOK_SECRET')
# The mock gateway exists only so the payment flow can be demonstrated without Razorpay keys.
PAYMENT_ALLOW_MOCK = env_bool('PAYMENT_ALLOW_MOCK', DEBUG)
PAYMENT_MOCK_SECRET = env('PAYMENT_MOCK_SECRET', SECRET_KEY)
FCM_ENABLED = env_bool('FCM_ENABLED', False)

# ---- One-time codes (sign in and register by email or phone) ----
OTP_TTL_SECONDS = int(env('OTP_TTL_SECONDS', '300'))
OTP_RESEND_SECONDS = int(env('OTP_RESEND_SECONDS', '30'))
# ---- Email (SMTP) ----
# Fill EMAIL_HOST, EMAIL_HOST_USER and EMAIL_HOST_PASSWORD and the server sends real mail, in development too.
# With none of them set, development prints each message in the server log (console) so you can still read the code.
# Production must have SMTP set up: `manage.py check --deploy` fails if it does not, and `manage.py test_email --to you@example.com` proves it.
# Email provider. Render Free blocks the usual mail ports (25, 465, 587), so Gmail SMTP cannot work there.
# Free options that DO work on Render Free:
#   * Brevo SMTP on port 2525  (EMAIL_HOST=smtp-relay.brevo.com, the port and TLS are chosen for you), or
#   * Brevo HTTPS API on port 443 (set BREVO_API_KEY).
# EMAIL_PROVIDER: auto (default: the API when BREVO_API_KEY is set, otherwise SMTP) | smtp | brevo | brevo_smtp
EMAIL_PROVIDER = env('EMAIL_PROVIDER', 'auto').strip().lower()
BREVO_API_KEY = env('BREVO_API_KEY')
_provider = ('brevo' if BREVO_API_KEY else 'smtp') if EMAIL_PROVIDER == 'auto' else ('smtp' if EMAIL_PROVIDER == 'brevo_smtp' else EMAIL_PROVIDER)
_brevo_smtp = EMAIL_PROVIDER == 'brevo_smtp' or 'brevo.com' in env('EMAIL_HOST').lower()
EMAIL_HOST = env('EMAIL_HOST', 'smtp-relay.brevo.com' if EMAIL_PROVIDER == 'brevo_smtp' else 'localhost')
EMAIL_HOST_USER = env('EMAIL_HOST_USER')
EMAIL_HOST_PASSWORD = env('EMAIL_HOST_PASSWORD').replace(' ', '')   # remove spaces copied from grouped app passwords
EMAIL_USE_SSL = env_bool('EMAIL_USE_SSL', False)                      # implicit TLS, normally port 465
EMAIL_PORT = int(env('EMAIL_PORT', '2525' if _brevo_smtp else ('465' if EMAIL_USE_SSL else '587')))
EMAIL_USE_TLS = env_bool('EMAIL_USE_TLS', not EMAIL_USE_SSL)          # STARTTLS (Brevo port 2525, Gmail 587)
EMAIL_TIMEOUT = int(env('EMAIL_TIMEOUT', '10'))
if EMAIL_USE_SSL and EMAIL_USE_TLS:
    raise ImproperlyConfigured('Set only one of EMAIL_USE_TLS and EMAIL_USE_SSL.')
_smtp_ready = bool(EMAIL_HOST_USER and EMAIL_HOST_PASSWORD)
# The "From" address must be one the provider has verified. A Brevo SMTP login (xxxx@smtp-brevo.com) is not an address, so it is skipped.
_login_is_address = '@' in EMAIL_HOST_USER and not EMAIL_HOST_USER.lower().endswith('@smtp-brevo.com')
BREVO_SENDER_EMAIL = env('BREVO_SENDER_EMAIL') or (EMAIL_HOST_USER if _login_is_address else '') or env('ADMIN_EMAIL')
BREVO_SENDER_NAME = env('BREVO_SENDER_NAME', 'Flexoryn AI')
if env('EMAIL_BACKEND'):
    EMAIL_BACKEND = env('EMAIL_BACKEND')
elif _provider == 'brevo':
    EMAIL_BACKEND = 'fitnexa.email_backends.BrevoEmailBackend'
elif _smtp_ready or not DEBUG:
    EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
else:
    EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'
EMAIL_IS_SMTP = EMAIL_BACKEND.endswith('smtp.EmailBackend')
EMAIL_IS_BREVO = EMAIL_BACKEND == 'fitnexa.email_backends.BrevoEmailBackend' and bool(BREVO_API_KEY and BREVO_SENDER_EMAIL)
EMAIL_IS_CONFIGURED = (EMAIL_IS_SMTP and _smtp_ready) or EMAIL_IS_BREVO
DEFAULT_FROM_EMAIL = env('DEFAULT_FROM_EMAIL', f'Flexoryn AI <{BREVO_SENDER_EMAIL}>' if '@' in BREVO_SENDER_EMAIL else 'Flexoryn AI <no-reply@flexoryn.local>')
EMAIL_REPLY_TO = env('EMAIL_REPLY_TO')
SERVER_EMAIL = env('SERVER_EMAIL', DEFAULT_FROM_EMAIL)
# Demo mode: one-click demo sign-in and the code shown on screen. Off by default everywhere except local development. Never enable it on a real gym.
DEMO_MODE = env_bool('DEMO_MODE', DEBUG)
API_DOCS_ENABLED = env_bool('API_DOCS_ENABLED', DEBUG)   # /api/schema/ and /api/docs/ (off in production by default)
DJANGO_ADMIN_ENABLED = env_bool('DJANGO_ADMIN_ENABLED', DEBUG)   # Django's built-in /django-admin/ site (off in production by default)
DEMO_ACCOUNTS = {'client': 'arjun@fitnexa.demo', 'trainer': 'ravi.trainer@fitnexa.demo', 'maintenance': 'suresh.tech@fitnexa.demo', 'admin': 'admin@fitnexa.demo'}
# The old password-only sign-up skips verification, so it is closed unless this is switched on.
ALLOW_PASSWORD_REGISTER = env_bool('ALLOW_PASSWORD_REGISTER', False)

LOGGING = {'version': 1, 'disable_existing_loggers': False,
           'handlers': {'console': {'class': 'logging.StreamHandler'}},
           'root': {'handlers': ['console'], 'level': env('LOG_LEVEL', 'INFO')}}


# Google Identity Services OAuth client ID (public identifier, not a secret).
GOOGLE_CLIENT_ID = env('GOOGLE_CLIENT_ID', default='555646210630-t8igh3au71hdqpmosrrkhge039ttdhjl.apps.googleusercontent.com')
