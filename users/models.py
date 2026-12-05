# ABOUTME: Defines the CFP application's custom user model.
# ABOUTME: Stores the flag for organization-wide administration.

from django.contrib.auth.models import AbstractUser
from django.db import models


class CustomUser(AbstractUser):
    is_superadmin = models.BooleanField(default=False)
