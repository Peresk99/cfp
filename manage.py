# ABOUTME: Provides the Django management command entry point.
# ABOUTME: Defaults to local development settings.

import os
import sys

from django.core.management import execute_from_command_line

if __name__ == "__main__":
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "meetup_cfp.settings.dev")
    execute_from_command_line(sys.argv)
