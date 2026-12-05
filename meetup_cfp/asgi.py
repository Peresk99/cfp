# ABOUTME: Exposes the Django ASGI application to the server.
# ABOUTME: Uses production settings unless the environment overrides them.

import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "meetup_cfp.settings.prod")
application = get_asgi_application()
