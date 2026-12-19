"""
Django settings for config project.

For more information on this file, see
https://docs.djangoproject.com/en/5.2/topics/settings/

For the full list of settings and their values, see
https://docs.djangoproject.com/en/5.2/ref/settings/
"""

from datetime import timedelta
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv
import os

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# Load environment variables from a .env file in the project root.
load_dotenv(BASE_DIR / ".env")


def get_env_variable(name, default=None, required=True):
    """
    Read an environment variable, failing loudly when a required one is
    missing instead of silently falling back to an insecure default.
    """
    value = os.getenv(name, default)
    if required and (value is None or value == ""):
        raise ImproperlyConfigured(
            f"Required environment variable '{name}' is not set. "
            f"Copy .env.example to .env and provide a value for '{name}'."
        )
    return value


def env_bool(name, default="False"):
    return get_env_variable(name, default, required=False).strip().lower() in (
        "1",
        "true",
        "yes",
        "on",
    )


# Quick-start development settings - unsuitable for production
# See https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = get_env_variable("DJANGO_SECRET_KEY")

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = env_bool("DJANGO_DEBUG", "False")

ALLOWED_HOSTS = [
    host.strip()
    for host in get_env_variable(
        "DJANGO_ALLOWED_HOSTS", default="localhost,127.0.0.1", required=False
    ).split(",")
    if host.strip()
]


# Application definition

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
    "rest_framework_simplejwt",
    "drf_spectacular",
]

LOCAL_APPS = [
    "accounts",
    "patients",
    "doctors",
    "mappings",
]

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"


# Database
# PostgreSQL is the only supported database for this project; all values are
# required and must come from the environment (see .env.example).
# https://docs.djangoproject.com/en/5.2/ref/settings/#databases

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": get_env_variable("DB_NAME"),
        "USER": get_env_variable("DB_USER"),
        "PASSWORD": get_env_variable("DB_PASSWORD"),
        "HOST": get_env_variable("DB_HOST"),
        "PORT": get_env_variable("DB_PORT"),
    }
}

# Optional: required by managed providers (e.g. Supabase) whose poolers only
# accept encrypted connections. Left unset, no sslmode is forced, so local
# and Docker PostgreSQL setups are unaffected.
_db_sslmode = get_env_variable("DB_SSLMODE", default=None, required=False)
if _db_sslmode:
    DATABASES["default"]["OPTIONS"] = {"sslmode": _db_sslmode}


# Custom user model
# Implemented in a later phase under accounts/models.py.
AUTH_USER_MODEL = "accounts.User"


# Password validation
# https://docs.djangoproject.com/en/5.2/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]


# Internationalization
# https://docs.djangoproject.com/en/5.2/topics/i18n/

LANGUAGE_CODE = "en-us"

TIME_ZONE = "UTC"

USE_I18N = True

USE_TZ = True


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/5.2/howto/static-files/

STATIC_URL = "static/"

# Default primary key field type
# https://docs.djangoproject.com/en/5.2/ref/settings/#default-auto-field

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# Django REST Framework
# https://www.django-rest-framework.org/api-guide/settings/

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.IsAuthenticated",
    ),
    "DEFAULT_PAGINATION_CLASS": "common.pagination.StandardResultsSetPagination",
    "PAGE_SIZE": 10,
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "common.exceptions.custom_exception_handler",
    # Suggested starting rates for an assignment-scale app. Each view opts in
    # with its own `throttle_scope`; endpoints without a scope are not
    # throttled by this. These limit accidental/automated abuse of the
    # auth endpoints, they are not a complete brute-force/DoS defense.
    "DEFAULT_THROTTLE_RATES": {
        "register": "5/min",
        "login": "10/min",
        "token_refresh": "30/min",
    },
}

# Cache (used for DRF's request throttling).
# LocMemCache lives inside a single process and resets on restart, which is
# fine for local development and for this assignment. In a real production
# deployment running multiple workers/servers, throttle counters must live
# in a shared cache (e.g. Redis via django-redis) so every process sees the
# same request counts — LocMemCache per-worker would let each worker apply
# the limit independently, effectively multiplying it.
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
    }
}


# Simple JWT
# https://django-rest-framework-simplejwt.readthedocs.io/en/latest/settings.html

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=int(os.getenv("JWT_ACCESS_TOKEN_LIFETIME_MIN", "60"))),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=int(os.getenv("JWT_REFRESH_TOKEN_LIFETIME_DAYS", "7"))),
    "ROTATE_REFRESH_TOKENS": False,
    "AUTH_HEADER_TYPES": ("Bearer",),
}


# drf-spectacular (OpenAPI schema generation)
# https://drf-spectacular.readthedocs.io/en/latest/settings.html

SPECTACULAR_DESCRIPTION = """
REST API for a healthcare application: user accounts with JWT authentication,
private patient records, a shared doctor directory, and patient-doctor assignments.

## Authentication (JWT)

1. `POST /api/auth/register/` - create an account (public).
2. `POST /api/auth/login/` - receive an `access` and a `refresh` token (public).
3. Click **Authorize** and paste the **access** token only (Swagger adds `Bearer `).
   Outside Swagger, send `Authorization: Bearer <access token>`.
4. Call the protected Patients, Doctors and Mappings endpoints.
5. When the access token expires (401), call `POST /api/auth/token/refresh/` with the
   `refresh` token to get a new access token (public). Refresh tokens are not rotated.

Register, login and token refresh are rate limited per client (429 with a
`Retry-After` header when exceeded). Every other endpoint requires a valid access token.

## Access rules

- **Patients** are private. Any authenticated user can create patients; each user can
  list, retrieve, update and delete only their own. Another user's patient returns
  **404**. The `owner` is always assigned by the backend.
- **Doctors** are a shared directory. Every authenticated user can list and retrieve all
  doctors; only the user who created a doctor can update or delete it (**403** otherwise).
  `created_by` is assigned by the backend.
- **Patient-doctor mappings**: you can assign any existing doctor to your own patients
  only. A patient-doctor pair can be mapped once (duplicates return **400**). You can see
  and delete only mappings of your own patients. Deleting a patient or a doctor deletes its
  mappings. On `/api/mappings/{id}/`, **GET treats `{id}` as a patient ID** and
  **DELETE treats `{id}` as a mapping ID**.

## Pagination

List endpoints return `{"count", "next", "previous", "results"}` with 10 items per page by
default. Use `?page=` and `?page_size=` (maximum 100).

## Errors

Every error response, including unexpected server errors (500), uses one envelope:

```json
{"success": false, "message": "Human-readable summary.", "errors": null}
```

`errors` is `null` or, for validation errors, an object mapping field names (or
`non_field_errors`) to lists of messages. A 500 response never includes internal details.
"""

SPECTACULAR_SETTINGS = {
    "TITLE": "Healthcare Backend API",
    "DESCRIPTION": SPECTACULAR_DESCRIPTION,
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    # Separate request/response components so read-only fields (id, owner,
    # timestamps) don't appear as request inputs and write-only fields
    # (password) don't appear in responses.
    "COMPONENT_SPLIT_REQUEST": True,
    "TAGS": [
        {"name": "Authentication", "description": "Registration, login and JWT token refresh (public)."},
        {"name": "Patients", "description": "Private patient records, visible only to their owner."},
        {"name": "Doctors", "description": "Shared doctor directory; only the creator can modify a doctor."},
        {
            "name": "Patient-Doctor Mappings",
            "description": "Assign doctors to your own patients. GET {id} = patient ID, DELETE {id} = mapping ID.",
        },
    ],
    "SWAGGER_UI_SETTINGS": {
        "persistAuthorization": True,
        "displayOperationId": True,
        "tryItOutEnabled": True,
    },
}


# Logging
# Keep this simple: log unexpected server errors and warnings to the
# console so they're visible during development and capturable in
# production. Never add request/response body logging here — patient
# medical data, passwords and tokens must never reach the logs.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "simple": {
            "format": "[{asctime}] {levelname} {name}: {message}",
            "style": "{",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "simple",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": "WARNING",
    },
    "loggers": {
        "django": {
            "handlers": ["console"],
            "level": "WARNING",
            "propagate": False,
        },
        # Used by common.exceptions for unexpected (500) errors.
        "healthcare": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
    },
}


# Production security settings
# All of these are OFF by default so local HTTP development keeps working
# unchanged. Set DJANGO_ENABLE_PRODUCTION_SECURITY=True (and run behind
# real HTTPS) to turn them on for a deployed environment.
_production_security = env_bool("DJANGO_ENABLE_PRODUCTION_SECURITY", "False")

SESSION_COOKIE_SECURE = _production_security
CSRF_COOKIE_SECURE = _production_security
SECURE_SSL_REDIRECT = _production_security

if _production_security:
    SECURE_HSTS_SECONDS = int(os.getenv("DJANGO_HSTS_SECONDS", "3600"))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
else:
    SECURE_HSTS_SECONDS = 0

# Only trust the X-Forwarded-Proto header when the app is actually
# deployed behind a reverse proxy that is configured to set it (and that
# strips/overwrites any client-supplied copy of that header). Without
# that guarantee, trusting the header would let a client spoof HTTPS and
# bypass SECURE_SSL_REDIRECT-related checks.
if env_bool("DJANGO_TRUST_PROXY_SSL_HEADER", "False"):
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
