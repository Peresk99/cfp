# ABOUTME: Verifies Cloudflare Turnstile tokens before proposals are saved.
# ABOUTME: Allows a no-key bypass only in local development.

import json
from urllib.parse import urlencode
from urllib.request import urlopen

from django.conf import settings
from django.core.exceptions import ValidationError

VERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"


def verify_captcha(token: str) -> None:
    site_key = settings.CAPTCHA_SITE_KEY
    secret = settings.CAPTCHA_SECRET_KEY
    if settings.CAPTCHA_ALLOW_UNCONFIGURED and not site_key and not secret:
        return
    if not site_key or not secret:
        raise ValidationError("Human verification is temporarily unavailable.")
    if not token or len(token) > 2048:
        raise ValidationError("Complete the human verification and try again.")

    try:
        with urlopen(VERIFY_URL, data=urlencode({"secret": secret, "response": token}).encode(), timeout=5) as response:
            result = json.loads(response.read(64 * 1024))
    except (OSError, ValueError) as error:
        raise ValidationError("Human verification is temporarily unavailable.") from error
    if not isinstance(result, dict) or result.get("success") is not True:
        raise ValidationError("Human verification failed. Please try again.")
