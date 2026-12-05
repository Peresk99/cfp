# ABOUTME: Registers CFP users with the Django admin.
# ABOUTME: Uses Django's built-in editing forms for AbstractUser.

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import CustomUser

admin.site.register(CustomUser, UserAdmin)
