# ABOUTME: Provides local development and test settings.
# ABOUTME: Uses SQLite and a local-only signing key.

from .base import *
from .base import BASE_DIR

DEBUG = True
SECRET_KEY = "django-insecure-local-development-only"
ALLOWED_HOSTS = ["*"]
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}}

CAPTCHA_ALLOW_UNCONFIGURED = True

EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
