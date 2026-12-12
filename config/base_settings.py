"""Django settings for Makolo."""

import os
from datetime import timedelta
from pathlib import Path
from urllib.parse import unquote, urlparse

from django.core.exceptions import ImproperlyConfigured


def env_bool(name: str, default: bool = False) -> bool:
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def env_list(name: str, default: str = "") -> list[str]:
    return [item.strip() for item in os.environ.get(name, default).split(",") if item.strip()]


BASE_DIR = Path(__file__).resolve().parent.parent
DJANGO_ENV = os.environ.get("DJANGO_ENV", "development").strip().lower()
VALID_ENVIRONMENTS = {"development", "test", "e2e", "production"}
if DJANGO_ENV not in VALID_ENVIRONMENTS:
    raise ImproperlyConfigured("DJANGO_ENV doit être development, test, e2e ou production.")

IS_DEVELOPMENT = DJANGO_ENV == "development"
IS_TEST = DJANGO_ENV == "test"
IS_E2E = DJANGO_ENV == "e2e"
IS_PRODUCTION = DJANGO_ENV == "production"
DEBUG = env_bool("DJANGO_DEBUG", default=IS_DEVELOPMENT)

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "").strip()
SECRET_KEY_FALLBACKS = env_list("DJANGO_SECRET_KEY_FALLBACKS")
if not SECRET_KEY:
    if IS_PRODUCTION:
        raise ImproperlyConfigured("DJANGO_SECRET_KEY doit être définie en production.")
    SECRET_KEY = "django-insecure-makolo-local-development-only-do-not-use-this-key-in-production-2026"

if IS_PRODUCTION:
    ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS")
    if not ALLOWED_HOSTS:
        raise ImproperlyConfigured("DJANGO_ALLOWED_HOSTS doit être définie en production.")
else:
    ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost,[::1]")

MAKOLO_PUBLIC_BASE_URL = os.environ.get(
    "MAKOLO_PUBLIC_BASE_URL",
    "http://127.0.0.1:9999" if not IS_PRODUCTION else "",
).rstrip("/")
if IS_PRODUCTION:
    if not MAKOLO_PUBLIC_BASE_URL:
        raise ImproperlyConfigured("MAKOLO_PUBLIC_BASE_URL doit être définie en production.")
    parsed_public_url = urlparse(MAKOLO_PUBLIC_BASE_URL)
    if parsed_public_url.scheme != "https" or not parsed_public_url.netloc:
        raise ImproperlyConfigured(
            "MAKOLO_PUBLIC_BASE_URL doit être une URL HTTPS absolue en production."
        )

if IS_PRODUCTION:
    CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS", MAKOLO_PUBLIC_BASE_URL)
else:
    CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS")

AUTH_USER_MODEL = "accounts.User"

DJANGO_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]
THIRD_PARTY_APPS = [
    "rest_framework",
    "drf_spectacular",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",
    "allauth",
    "allauth.account",
    "allauth.socialaccount",
    "allauth.socialaccount.providers.google",
    "allauth.socialaccount.providers.facebook",
    "allauth.socialaccount.providers.microsoft",
    "allauth.socialaccount.providers.openid_connect",
]
LOCAL_APPS = [
    "core",
    "accounts",
    "authorization.apps.AuthorizationConfig",
    "organizations",
    "groups.apps.GroupsConfig",
    "geography.apps.GeographyConfig",
    "activities.apps.ActivitiesConfig",
    "journeys.apps.JourneysConfig",
    "capacity.apps.CapacityConfig",
    "commerce.apps.CommerceConfig",
    "access.apps.AccessConfig",
    "events",
    "tickets",
    "scanner",
    "payments",
    "notifications",
    "automation",
    "partners",
    "crm",
    "promotions.apps.PromotionsConfig",
    "loyalty.apps.LoyaltyConfig",
    "analytics_app",
    "operations.apps.OperationsConfig",
    "discovery.apps.DiscoveryConfig",
    "growth.apps.GrowthConfig",
    "projector.apps.ProjectorConfig",
]
INSTALLED_APPS = [*DJANGO_APPS, *THIRD_PARTY_APPS, *LOCAL_APPS]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "core.security_headers.FrontendSecurityHeadersMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "core.web.request_context.MakoloRequestContextMiddleware",
    "core.web.performance.PerformanceEnvelopeMiddleware",
    "allauth.account.middleware.AccountMiddleware",
    "growth.middleware.MarketingSessionUserMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "accounts.identifier_setup.IdentifierSetupMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# HTTP remains available without the explicitly configured realtime deployment.
CONVERSATIONS_REALTIME_ENABLED = env_bool("CONVERSATIONS_REALTIME_ENABLED")
CONVERSATIONS_REDIS_URL = os.environ.get("CONVERSATIONS_REDIS_URL", "").strip()
CONVERSATIONS_REDIS_PREFIX = os.environ.get("CONVERSATIONS_REDIS_PREFIX", f"makolo:{DJANGO_ENV}:conversations")
CONVERSATIONS_REALTIME_EDIT_SECONDS = 900
CONVERSATIONS_REALTIME_FRAME_BYTES = 4096
CONVERSATIONS_REALTIME_MAX_SUBSCRIPTIONS = 20
CHANNEL_LAYERS = {}
if CONVERSATIONS_REALTIME_ENABLED:
    if not CONVERSATIONS_REDIS_URL or urlparse(CONVERSATIONS_REDIS_URL).scheme not in {"redis", "rediss"}:
        raise ImproperlyConfigured("CONVERSATIONS_REDIS_URL est obligatoire pour le temps réel.")
    CHANNEL_LAYERS = {"default": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {"hosts": [CONVERSATIONS_REDIS_URL], "prefix": CONVERSATIONS_REDIS_PREFIX,
                   "expiry": 30, "group_expiry": 120, "capacity": 100},
    }}

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "notifications.context_processors.notifications_summary",
            ],
        },
    },
]

# A hosted PostgreSQL URL is optional; local development still defaults to SQLite.
# Explicit DJANGO_DATABASE_* values take precedence over the URL.
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
DATABASE_ENGINE = os.environ.get(
    "DJANGO_DATABASE_ENGINE", "postgresql" if DATABASE_URL else "sqlite"
).strip().lower()
if DATABASE_ENGINE == "sqlite":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": Path(os.environ.get("DJANGO_DB_PATH", BASE_DIR / "db.sqlite3")),
            "OPTIONS": {
                "timeout": int(os.environ.get("DJANGO_SQLITE_TIMEOUT_SECONDS", "20")),
            },
        }
    }
elif DATABASE_ENGINE in {"postgresql", "postgres"}:
    database_url = urlparse(DATABASE_URL) if DATABASE_URL else None
    if database_url and database_url.scheme not in {"postgres", "postgresql"}:
        raise ImproperlyConfigured("DATABASE_URL doit utiliser postgres:// ou postgresql://.")
    database_url_name = unquote(database_url.path.lstrip("/")) if database_url else ""
    database_url_user = unquote(database_url.username or "") if database_url else ""
    database_url_password = unquote(database_url.password or "") if database_url else ""
    database_url_host = (database_url.hostname or "") if database_url else ""
    database_url_port = str(database_url.port or 5432) if database_url else "5432"
    database_options = {
        "connect_timeout": int(
            os.environ.get("DJANGO_DATABASE_CONNECT_TIMEOUT_SECONDS", "5")
        ),
    }
    database_sslmode = os.environ.get("DJANGO_DATABASE_SSLMODE", "").strip()
    database_sslrootcert = os.environ.get("DJANGO_DATABASE_SSLROOTCERT", "").strip()
    if database_sslmode:
        database_options["sslmode"] = database_sslmode
    if database_sslrootcert:
        database_options["sslrootcert"] = database_sslrootcert

    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.environ.get("DJANGO_DATABASE_NAME", database_url_name).strip(),
            "USER": os.environ.get("DJANGO_DATABASE_USER", database_url_user).strip(),
            "PASSWORD": os.environ.get("DJANGO_DATABASE_PASSWORD", database_url_password),
            "HOST": os.environ.get("DJANGO_DATABASE_HOST", database_url_host).strip(),
            "PORT": os.environ.get("DJANGO_DATABASE_PORT", database_url_port).strip(),
            "CONN_MAX_AGE": int(os.environ.get("DJANGO_DATABASE_CONN_MAX_AGE", "60")),
            "CONN_HEALTH_CHECKS": env_bool("DJANGO_DATABASE_CONN_HEALTH_CHECKS", True),
            "OPTIONS": database_options,
        }
    }
    missing_database_settings = [
        name
        for name, value in (
            ("DJANGO_DATABASE_NAME", DATABASES["default"]["NAME"]),
            ("DJANGO_DATABASE_USER", DATABASES["default"]["USER"]),
            ("DJANGO_DATABASE_HOST", DATABASES["default"]["HOST"]),
        )
        if not value
    ]
    if missing_database_settings:
        raise ImproperlyConfigured(
            "Configuration PostgreSQL incomplète: "
            + ", ".join(missing_database_settings)
            + "."
        )
else:
    raise ImproperlyConfigured("DJANGO_DATABASE_ENGINE doit être sqlite ou postgresql.")

AUTHENTICATION_BACKENDS = [
    "accounts.auth_backends.MakoloAccountBackend",
    "allauth.account.auth_backends.AuthenticationBackend",
]

# django-allauth owns only the external provider handshake. Makolo keeps its
# existing local login/password-reset journeys and canonical Profile identity.
ACCOUNT_ADAPTER = "accounts.account_adapter.MakoloAccountAdapter"
SOCIALACCOUNT_ONLY = True
SOCIALACCOUNT_AUTO_SIGNUP = True
SOCIALACCOUNT_EMAIL_REQUIRED = False
SOCIALACCOUNT_QUERY_EMAIL = True
SOCIALACCOUNT_EMAIL_AUTHENTICATION = False
SOCIALACCOUNT_STORE_TOKENS = False
SOCIALACCOUNT_LOGIN_ON_GET = False
SOCIALACCOUNT_ADAPTER = "accounts.social_adapter.MakoloSocialAccountAdapter"
ACCOUNT_EMAIL_VERIFICATION = "none"
ACCOUNT_SIGNUP_FIELDS = ["username*"]
SOCIALACCOUNT_PROVIDERS = {
    "google": {
        "SCOPE": ["profile", "email"],
        "OAUTH_PKCE_ENABLED": True,
    },
    "facebook": {
        "METHOD": "oauth2",
        "SCOPE": ["email", "public_profile"],
        "VERIFIED_EMAIL": False,
    },
    "microsoft": {},
    "openid_connect": {
        "OAUTH_PKCE_ENABLED": True,
    },
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
PASSWORD_RESET_TIMEOUT = int(os.environ.get("DJANGO_PASSWORD_RESET_TIMEOUT_SECONDS", "3600"))

LANGUAGE_CODE = "fr"
TIME_ZONE = "Africa/Lubumbashi"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = Path(os.environ.get("DJANGO_STATIC_ROOT", BASE_DIR / "staticfiles"))
STATICFILES_DIRS = []
LOCAL_STATIC_DIR = BASE_DIR / "static"
if LOCAL_STATIC_DIR.exists():
    STATICFILES_DIRS.append(LOCAL_STATIC_DIR)

DEFAULT_STORAGE_BACKEND = os.environ.get(
    "DJANGO_DEFAULT_STORAGE_BACKEND",
    "django.core.files.storage.FileSystemStorage",
).strip()
if not DEFAULT_STORAGE_BACKEND:
    raise ImproperlyConfigured("DJANGO_DEFAULT_STORAGE_BACKEND ne peut pas être vide.")

STORAGES = {
    "default": {"BACKEND": DEFAULT_STORAGE_BACKEND},
    "staticfiles": {
        "BACKEND": (
            "django.contrib.staticfiles.storage.StaticFilesStorage"
            if IS_TEST
            else "whitenoise.storage.CompressedManifestStaticFilesStorage"
        )
    },
}
WHITENOISE_USE_FINDERS = IS_DEVELOPMENT
WHITENOISE_MANIFEST_STRICT = IS_PRODUCTION or IS_E2E

MAKOLO_CONTENT_SECURITY_POLICY = "; ".join(
    [
        "default-src 'self'",
        "base-uri 'self'",
        "connect-src 'self'",
        "font-src 'self'",
        "form-action 'self'",
        "frame-ancestors 'none'",
        "frame-src 'none'",
        "img-src 'self' data: blob:",
        "media-src 'self' blob:",
        "object-src 'none'",
        "script-src 'self'",
        "style-src 'self' 'unsafe-inline'",
        "worker-src 'self' blob:",
    ]
)
MAKOLO_PERMISSIONS_POLICY = "camera=(self), microphone=(), geolocation=()"

MEDIA_URL = "/media/"
MEDIA_ROOT = Path(os.environ.get("DJANGO_MEDIA_ROOT", BASE_DIR / "media"))
MAKOLO_OBSERVER_ARTIFACT_ROOT = Path(
    os.environ.get(
        "MAKOLO_OBSERVER_ARTIFACT_ROOT",
        MEDIA_ROOT.parent / "observer_artifacts",
    )
)
MAKOLO_BACKUP_DIR = Path(os.environ.get("MAKOLO_BACKUP_DIR", BASE_DIR / "backups"))
DATA_UPLOAD_MAX_MEMORY_SIZE = int(
    os.environ.get("DJANGO_DATA_UPLOAD_MAX_MEMORY_SIZE", str(12 * 1024 * 1024))
)
FILE_UPLOAD_MAX_MEMORY_SIZE = int(
    os.environ.get("DJANGO_FILE_UPLOAD_MAX_MEMORY_SIZE", str(3 * 1024 * 1024))
)
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGIN_URL = "core:login"
LOGIN_REDIRECT_URL = "core:dashboard"
LOGOUT_REDIRECT_URL = "core:login"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": ("rest_framework.permissions.IsAuthenticated",),
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_RENDERER_CLASSES": (
        "rest_framework.renderers.JSONRenderer",
        "rest_framework.renderers.BrowsableAPIRenderer",
    ),
    "DEFAULT_PARSER_CLASSES": (
        "rest_framework.parsers.JSONParser",
        "rest_framework.parsers.FormParser",
        "rest_framework.parsers.MultiPartParser",
    ),
    "DEFAULT_FILTER_BACKENDS": (
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ),
    "EXCEPTION_HANDLER": "core.api.exceptions.custom_exception_handler",
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
}

SPECTACULAR_SETTINGS = {
    "TITLE": "Makolo API",
    "DESCRIPTION": "Contrats API v1 de Makolo. Les vérités métier restent propriétaires de leurs domaines.",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "SERVE_PERMISSIONS": ["rest_framework.permissions.IsAuthenticated"],
    # Existing APIViews are not all schema-annotated yet. The supported-client
    # contract is enforced separately by scripts/check_openapi_contract.py.
    "DISABLE_ERRORS_AND_WARNINGS": True,
    # Schema quality is enforced in the dedicated API Contract workflow.
    # Avoid re-emitting legacy APIView inference warnings during Django's
    # security-focused `check --deploy`.
    "ENABLE_DJANGO_DEPLOY_CHECK": False,
}

MAKOLO_FIREBASE_PUSH_ENABLED = env_bool("MAKOLO_FIREBASE_PUSH_ENABLED", False)
MAKOLO_FIREBASE_PROJECT_ID = os.environ.get("MAKOLO_FIREBASE_PROJECT_ID", "").strip()
MAKOLO_FIREBASE_SERVICE_ACCOUNT_FILE = os.environ.get(
    "MAKOLO_FIREBASE_SERVICE_ACCOUNT_FILE",
    "",
).strip()
MAKOLO_PUSH_INCLUDE_MESSAGE_CONTENT = env_bool(
    "MAKOLO_PUSH_INCLUDE_MESSAGE_CONTENT",
    False,
)

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "CHECK_REVOKE_TOKEN": True,
    "UPDATE_LAST_LOGIN": False,
    "ALGORITHM": "HS256",
    "SIGNING_KEY": SECRET_KEY,
    "AUTH_HEADER_TYPES": ("Bearer",),
    "AUTH_HEADER_NAME": "HTTP_AUTHORIZATION",
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
    "TOKEN_TYPE_CLAIM": "token_type",
}

if IS_E2E:
    EMAIL_BACKEND = "django.core.mail.backends.filebased.EmailBackend"
    EMAIL_FILE_PATH = Path(
        os.environ.get("DJANGO_EMAIL_FILE_PATH", BASE_DIR / ".e2e-emails")
    )
    EMAIL_FILE_PATH.mkdir(parents=True, exist_ok=True)
elif IS_TEST:
    EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
else:
    EMAIL_BACKEND = os.environ.get(
        "DJANGO_EMAIL_BACKEND",
        "django.core.mail.backends.console.EmailBackend",
    )
    EMAIL_HOST = os.environ.get("DJANGO_EMAIL_HOST", "").strip()
    EMAIL_PORT = int(os.environ.get("DJANGO_EMAIL_PORT", "587"))
    EMAIL_USE_TLS = env_bool("DJANGO_EMAIL_USE_TLS", True)
    EMAIL_USE_SSL = env_bool("DJANGO_EMAIL_USE_SSL", False)
    EMAIL_HOST_USER = os.environ.get("DJANGO_EMAIL_HOST_USER", "").strip()
    EMAIL_HOST_PASSWORD = os.environ.get("DJANGO_EMAIL_HOST_PASSWORD", "")
    EMAIL_TIMEOUT = int(os.environ.get("DJANGO_EMAIL_TIMEOUT_SECONDS", "10"))
    if EMAIL_USE_TLS and EMAIL_USE_SSL:
        raise ImproperlyConfigured(
            "DJANGO_EMAIL_USE_TLS et DJANGO_EMAIL_USE_SSL ne peuvent pas être activés ensemble."
        )
    if EMAIL_BACKEND == "django.core.mail.backends.smtp.EmailBackend" and not EMAIL_HOST:
        raise ImproperlyConfigured(
            "DJANGO_EMAIL_HOST doit être défini quand le backend SMTP est activé."
        )
DEFAULT_FROM_EMAIL = os.environ.get("DJANGO_DEFAULT_FROM_EMAIL", "Makolo <noreply@localhost>")

# Public legal identity and monitored contact; never infer them from SMTP credentials.
MAKOLO_LEGAL_OPERATOR = os.environ.get("MAKOLO_LEGAL_OPERATOR", "").strip()
MAKOLO_PRIVACY_CONTACT_EMAIL = os.environ.get("MAKOLO_PRIVACY_CONTACT_EMAIL", "").strip()

PAYMENTS_SANDBOX_ENABLED = env_bool(
    "PAYMENTS_SANDBOX_ENABLED",
    default=IS_DEVELOPMENT or IS_TEST or IS_E2E,
)
PAYMENTS_WEBHOOK_SECRET = os.environ.get(
    "PAYMENTS_WEBHOOK_SECRET",
    "makolo-local-webhook-secret" if not IS_PRODUCTION else "",
)
if IS_PRODUCTION and PAYMENTS_SANDBOX_ENABLED and not PAYMENTS_WEBHOOK_SECRET:
    raise ImproperlyConfigured(
        "PAYMENTS_WEBHOOK_SECRET doit être défini quand le sandbox paiement est activé en production."
    )

SESSION_COOKIE_NAME = "makolo_sessionid"
CSRF_COOKIE_NAME = "makolo_csrftoken"
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = False
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = int(
    os.environ.get("DJANGO_SESSION_COOKIE_AGE_SECONDS", str(14 * 24 * 3600))
)
SESSION_SAVE_EVERY_REQUEST = False
SESSION_EXPIRE_AT_BROWSER_CLOSE = env_bool("DJANGO_SESSION_EXPIRE_AT_BROWSER_CLOSE", False)

SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
SECURE_REFERRER_POLICY = "same-origin"

if IS_PRODUCTION:
    if DEBUG:
        raise ImproperlyConfigured("DJANGO_DEBUG ne doit pas être activé en production.")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    X_FRAME_OPTIONS = "DENY"
    SECURE_REFERRER_POLICY = "same-origin"
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = env_bool("DJANGO_SECURE_SSL_REDIRECT", True)
    SECURE_HSTS_SECONDS = int(os.environ.get("DJANGO_SECURE_HSTS_SECONDS", "31536000"))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = env_bool("DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS", False)
    SECURE_HSTS_PRELOAD = env_bool("DJANGO_SECURE_HSTS_PRELOAD", False)
else:
    SESSION_COOKIE_SECURE = False
    CSRF_COOKIE_SECURE = False
    SECURE_SSL_REDIRECT = False
    SECURE_HSTS_SECONDS = 0
    SECURE_HSTS_INCLUDE_SUBDOMAINS = False
    SECURE_HSTS_PRELOAD = False

LOG_LEVEL = os.environ.get("DJANGO_LOG_LEVEL", "INFO" if DEBUG else "WARNING").upper()
LOG_DIR = Path(os.environ.get("DJANGO_LOG_DIR", BASE_DIR / "logs"))
LOG_DIR.mkdir(parents=True, exist_ok=True)
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {
        "redact_sensitive": {
            "()": "core.logging_filters.SensitiveDataFilter",
        },
    },
    "formatters": {
        "verbose": {
            "format": "{levelname} {asctime} {name} {process:d} {thread:d} {message}",
            "style": "{",
        },
        "simple": {"format": "{levelname} {name}: {message}", "style": "{"},
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "simple",
            "filters": ["redact_sensitive"],
        },
        "django_file": {
            "class": "logging.handlers.RotatingFileHandler",
            "filename": LOG_DIR / "django.log",
            "maxBytes": int(os.environ.get("DJANGO_LOG_MAX_BYTES", str(5 * 1024 * 1024))),
            "backupCount": int(os.environ.get("DJANGO_LOG_BACKUP_COUNT", "5")),
            "formatter": "verbose",
            "filters": ["redact_sensitive"],
        },
        "security_file": {
            "class": "logging.handlers.RotatingFileHandler",
            "filename": LOG_DIR / "security.log",
            "maxBytes": int(os.environ.get("DJANGO_LOG_MAX_BYTES", str(5 * 1024 * 1024))),
            "backupCount": int(os.environ.get("DJANGO_LOG_BACKUP_COUNT", "5")),
            "formatter": "verbose",
            "filters": ["redact_sensitive"],
        },
    },
    "loggers": {
        "django": {
            "handlers": ["console", "django_file"],
            "level": LOG_LEVEL,
            "propagate": False,
        },
        "django.security": {
            "handlers": ["console", "security_file"],
            "level": "WARNING",
            "propagate": False,
        },
        "makolo": {
            "handlers": ["console", "django_file"],
            "level": LOG_LEVEL,
            "propagate": False,
        },
        "core": {
            "handlers": ["console", "django_file"],
            "level": LOG_LEVEL,
            "propagate": False,
        },
    },
}

MAKOLO_PERFORMANCE_LOGGING = env_bool("MAKOLO_PERFORMANCE_LOGGING", False)
MAKOLO_PERFORMANCE_WARN_MS = float(os.environ.get("MAKOLO_PERFORMANCE_WARN_MS", "0"))
MAKOLO_PERFORMANCE_WARN_QUERIES = int(os.environ.get("MAKOLO_PERFORMANCE_WARN_QUERIES", "0"))
MAKOLO_PERFORMANCE_WARN_KB = float(os.environ.get("MAKOLO_PERFORMANCE_WARN_KB", "0"))

INTERNAL_IPS = ["127.0.0.1"]

if IS_TEST or IS_E2E:
    PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
if IS_TEST:
    EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
