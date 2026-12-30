import asyncio
import logging
import os
import sys
import tomllib
from pathlib import Path
from zoneinfo import ZoneInfo

import dj_database_url
from dbca_utils.utils import env
from django.core.exceptions import DisallowedHost
from django.core.handlers.asgi import RequestAborted
from django.db.utils import OperationalError
from django.urls import reverse_lazy
from sentry_sdk.types import Event, Hint

# Project paths
# Build paths inside the project like this: os.path.join(BASE_DIR, ...)
BASE_DIR = str(Path(__file__).resolve().parents[1])

# Application definition
pyproject = open(os.path.join(BASE_DIR, "pyproject.toml"), "rb")
project = tomllib.load(pyproject)
pyproject.close()
APPLICATION_VERSION_NO = project["project"]["version"]
DEBUG = env("DEBUG", False)
SECRET_KEY = env("SECRET_KEY", "PlaceholderSecretKey")
CSRF_COOKIE_SECURE = env("CSRF_COOKIE_SECURE", False)
CSRF_COOKIE_NAME = env("CSRF_COOKIE_NAME", "resource_tracking_csrftoken")
CSRF_TRUSTED_ORIGINS = env("CSRF_TRUSTED_ORIGINS", "http://127.0.0.1").split(",")
SESSION_COOKIE_SECURE = env("SESSION_COOKIE_SECURE", False)
SESSION_COOKIE_NAME = env("SESSION_COOKIE_NAME", "resource_tracking_sessionid")
if not DEBUG:
    ALLOWED_HOSTS = env("ALLOWED_HOSTS", "localhost").split(",")
else:
    ALLOWED_HOSTS = ["*"]
INTERNAL_IPS = ["127.0.0.1", "::1"]
ROOT_URLCONF = "resource_tracking.urls"
WSGI_APPLICATION = "resource_tracking.wsgi.application"
STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        # Use whitenoise to add compression and caching support for static files.
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}
DEVICE_HTTP_CACHE_TIMEOUT = env("DEVICE_HTTP_CACHE_TIMEOUT", 60)
GEOSERVER_URL = env("GEOSERVER_URL", "")
LOGIN_URL = reverse_lazy("admin:login")
LOGIN_REDIRECT_URL = reverse_lazy("admin:index")
INSTALLED_APPS = [
    "whitenoise.runserver_nostatic",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.gis",
    "crispy_forms",
    "crispy_bootstrap5",
    "tastypie",
    "django_extensions",
    "djgeojson",
    "tracking",
]
MIDDLEWARE = [
    "resource_tracking.middleware.HealthCheckMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "dbca_utils.middleware.SSOLoginMiddleware",
]
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]
DEFAULT_AUTO_FIELD = "django.db.models.AutoField"

# Email settings
EMAIL_HOST = env("EMAIL_HOST", "email.host")
EMAIL_PORT = env("EMAIL_PORT", 25)
EMAIL_USER = env("EMAIL_USER", "username")
EMAIL_PASSWORD = env("EMAIL_PASSWORD", "password")
EMAIL_IRIDITRAK = env("EMAIL_IRIDITRAK", "sbdservice@sbd.iridium.com")
EMAIL_SPOT = env("EMAIL_SPOT", "noreply@findmespot.com")
EMAIL_MP70 = env("EMAIL_MP70", "sierrawireless_v1@mail.lan.fyi")

SERIALIZATION_MODULES = {
    "geojson": "djgeojson.serializers",
}


# Database
DATABASES = {
    # Defined in the DATABASE_URL env variable.
    "default": dj_database_url.config(),
}

# Set database timezone.
DATABASES["default"]["TIME_ZONE"] = "Australia/Perth"
# We're using ASGI, so explicitly disable persistent connections.
# Reference: https://docs.djangoproject.com/en/dev/ref/databases/#persistent-connections
DATABASES["default"]["CONN_MAX_AGE"] = 0
# Don't use Django native pooling, instead rely on service-side pooling (PgBouncer).
DATABASES["default"]["OPTIONS"] = {"pool": False}
# PgBouncer uses trancsaction pooling, so disable server side cursors.
# Reference: https://docs.djangoproject.com/en/dev/ref/databases/#server-side-cursors
DATABASES["default"]["DISABLE_SERVER_SIDE_CURSORS"] = True

# Project authentication settings
AUTHENTICATION_BACKENDS = ("django.contrib.auth.backends.ModelBackend",)

# Internationalization
LANGUAGE_CODE = "en-us"
TIME_ZONE = "Australia/Perth"
TZ = ZoneInfo(TIME_ZONE)
USE_I18N = True
USE_TZ = True


# Static files (CSS, JavaScript, Images)
STATIC_URL = "/static/"
STATIC_ROOT = os.path.join(BASE_DIR, "staticfiles")
STATICFILES_DIRS = (
    os.path.join(BASE_DIR, "resource_tracking", "static"),
    os.path.join(BASE_DIR, "tracking", "static"),
)
WHITENOISE_ROOT = STATIC_ROOT

# Logging settings - log to stdout
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {
            "format": "{asctime} {levelname} {name} {message}",
            "style": "{",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "verbose",
            "stream": sys.stdout,
            "level": "INFO",
        },
    },
    "loggers": {
        "": {
            "handlers": ["console"],
            "level": "INFO",
        },
    },
}

#
# Tastypie settings
TASTYPIE_DEFAULT_FORMATS = ["json"]
TASTYPIE_DATETIME_FORMATTING = "iso-8601-strict"


# Crispy forms config
CRISPY_ALLOWED_TEMPLATE_PACKS = "bootstrap5"
CRISPY_TEMPLATE_PACK = "bootstrap5"


def sentry_excluded_exceptions(event: Event, hint: Hint) -> Event | None:
    """Exclude defined class(es) of Exception from being reported to Sentry.
    These exception classes are generally related to operational or configuration issues,
    and they are not errors that we want to capture.
    https://docs.sentry.io/platforms/python/configuration/filtering/#filtering-error-events
    """
    exc_info = hint.get("exc_info")
    if not exc_info:
        return event

    exc_type, _, _ = exc_info

    # Ignored exception classes:
    # Ignore normal client disconnects
    # Exclude exceptions related to host requests not in ALLOWED_HOSTS.
    # Exclude database-related errors (connection error, timeout, DNS failure, etc.)
    if issubclass(exc_type, (RequestAborted, asyncio.CancelledError, DisallowedHost, OperationalError)):
        return None

    return event


# Sentry settings
SENTRY_DSN = env("SENTRY_DSN", None, value_type=str)
SENTRY_ENVIRONMENT = env("SENTRY_ENVIRONMENT", None, value_type=str)
SENTRY_SAMPLE_RATE = env("SENTRY_SAMPLE_RATE", 1.0)  # Error sampling rate, default all errors
SENTRY_TRACES_SAMPLE_RATE = env("SENTRY_TRACES_SAMPLE_RATE", None, value_type=float)  # Traces sampling, default off
if SENTRY_DSN and SENTRY_ENVIRONMENT:
    import sentry_sdk
    from sentry_sdk.integrations.django import DjangoIntegration
    from sentry_sdk.integrations.logging import LoggingIntegration

    sentry_sdk.init(
        dsn=SENTRY_DSN,
        release=APPLICATION_VERSION_NO,
        environment=SENTRY_ENVIRONMENT,
        integrations=[
            DjangoIntegration(cache_spans=False, signals_spans=False),
            LoggingIntegration(level=None, breadcrumb_level=logging.WARNING, event_level=logging.ERROR),
        ],
        sample_rate=SENTRY_SAMPLE_RATE,
        before_send=sentry_excluded_exceptions,
        traces_sample_rate=SENTRY_TRACES_SAMPLE_RATE,
    )

# User group allowed to edit device metadata.
DEVICE_EDITOR_USER_GROUP = env("DEVICE_EDITOR_USER_GROUP", "Edit Resource Tracking Device")

# Tracking data source configuration.
TRACPLUS_URL = env("TRACPLUS_URL", "")
DFES_URL = env("DFES_URL", "")
DFES_USER = env("DFES_USER", "")
DFES_PASS = env("DFES_PASS", "")
TRACERTRAK_URL = env("TRACERTRAK_URL", "")
TRACERTRAK_AUTH_TOKEN = env("TRACERTRAK_AUTH_TOKEN", "")
NETSTAR_URL = env("NETSTAR_URL", "")
NETSTAR_USER = env("NETSTAR_USER", "")
NETSTAR_PASS = env("NETSTAR_PASS", "")

# Maximum allowable delay (minutes) for tracking device types.
TRACKING_POINTS_MAX_DELAY_MINUTES = env("TRACKING_POINTS_MAX_DELAY_MINUTES", None)  # All device types.

# Caching configuration.
VALKEY_CACHE_HOST = env("VALKEY_CACHE_HOST", None)
if VALKEY_CACHE_HOST:
    CACHES = {
        "default": {
            "BACKEND": "django_valkey.cache.ValkeyCache",
            "LOCATION": VALKEY_CACHE_HOST,
            "OPTIONS": {
                "SOCKET_CONNECT_TIMEOUT": 5,  # seconds
                "SOCKET_TIMEOUT": 5,  # seconds
            },
        }
    }
else:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        }
    }
