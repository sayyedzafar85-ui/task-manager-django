import os
import sys
from pathlib import Path

import certifi
import pymysql
from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

# PyMySQL is pure Python, so it installs on Vercel where mysqlclient can't be built.
pymysql.version_info = (2, 2, 1, "final", 0)
pymysql.install_as_MySQLdb()

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def env(key, default=None):
    return os.environ.get(key, default)


def env_bool(key, default=False):
    return str(env(key, default)).strip().lower() in {"1", "true", "yes", "on"}


def env_list(key, default=""):
    return [item.strip() for item in str(env(key, default)).split(",") if item.strip()]


TESTING = len(sys.argv) > 1 and sys.argv[1] == "test"
DEBUG = env_bool("DJANGO_DEBUG", False)

SECRET_KEY = env("DJANGO_SECRET_KEY")
if not SECRET_KEY:
    if not (DEBUG or TESTING):
        raise ImproperlyConfigured("DJANGO_SECRET_KEY must be set in production.")
    SECRET_KEY = "dev-only-insecure-key"

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,.vercel.app")

INSTALLED_APPS = [
    "corsheaders",
    "rest_framework",
    "tasks",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
APPEND_SLASH = False

# Must be the same as APP_TIMEZONE in the Laravel API.
TIME_ZONE = env("APP_TIMEZONE", "UTC")
USE_TZ = True
USE_I18N = False

if TESTING:
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
elif env("DB_CONNECTION", "mysql") == "sqlite":
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": env("DB_DATABASE")}}
else:
    db_options = {"charset": "utf8mb4"}
    if env_bool("DB_SSL"):
        db_options["ssl"] = {"ca": env("DB_SSL_CA") or certifi.where()}

    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.mysql",
            "HOST": env("DB_HOST", "127.0.0.1"),
            "PORT": env("DB_PORT", "3306"),
            "NAME": env("DB_DATABASE", "task_manager"),
            "USER": env("DB_USERNAME", "root"),
            "PASSWORD": env("DB_PASSWORD", ""),
            "TIME_ZONE": TIME_ZONE,
            "CONN_MAX_AGE": int(env("DB_CONN_MAX_AGE", "0")),
            "OPTIONS": db_options,
        }
    }

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["tasks.authentication.SanctumTokenAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "DEFAULT_THROTTLE_CLASSES": ["rest_framework.throttling.UserRateThrottle"],
    "DEFAULT_THROTTLE_RATES": {"user": env("API_RATE_LIMIT", "120/min")},
    "EXCEPTION_HANDLER": "tasks.exceptions.api_exception_handler",
    "UNAUTHENTICATED_USER": None,
}

SANCTUM_TOKENABLE_TYPE = env("SANCTUM_TOKENABLE_TYPE", "App\\Models\\User")
CRON_SECRET = env("CRON_SECRET", "")

cors_origins = env_list("CORS_ALLOWED_ORIGINS", "http://localhost:5173")
if "*" in cors_origins:
    CORS_ALLOW_ALL_ORIGINS = True
else:
    CORS_ALLOWED_ORIGINS = cors_origins

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "no-referrer"
X_FRAME_OPTIONS = "DENY"
if not DEBUG:
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True

TEST_RUNNER = "config.test_runner.ManagedModelTestRunner"

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": env("LOG_LEVEL", "INFO")},
}
