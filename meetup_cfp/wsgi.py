# ABOUTME: Exposes the Django WSGI application to the server.
# ABOUTME: Uses production settings unless the environment overrides them.

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "meetup_cfp.settings.prod")
application = get_wsgi_application()
