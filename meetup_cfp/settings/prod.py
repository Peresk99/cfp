# ABOUTME: Reads production settings from the environment.
# ABOUTME: Uses PostgreSQL and requires explicit host and secret configuration.

from os import environ
from urllib.parse import parse_qsl, unquote, urlsplit

from django.core.exceptions import ImproperlyConfigured

from .base import *

DEBUG = False
SECRET_KEY = environ["SECRET_KEY"]
ALLOWED_HOSTS = [host.strip() for host in environ["ALLOWED_HOSTS"].split(",") if host.strip()]

database_url = urlsplit(environ["DATABASE_URL"])
database_name = unquote(database_url.path.removeprefix("/"))
if database_url.scheme not in {"postgres", "postgresql"} or not database_name:
    raise ImproperlyConfigured("DATABASE_URL must be a PostgreSQL URL with a database name.")

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": database_name,
        "USER": unquote(database_url.username or ""),
        "PASSWORD": unquote(database_url.password or ""),
        "HOST": database_url.hostname or "",
        "PORT": database_url.port or "",
        "OPTIONS": dict(parse_qsl(database_url.query)),
    },
}

SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True

CAPTCHA_SITE_KEY = environ.get("CAPTCHA_SITE_KEY", "")
CAPTCHA_SECRET_KEY = environ.get("CAPTCHA_SECRET_KEY", "")
