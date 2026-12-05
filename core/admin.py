# ABOUTME: Makes organization settings and shared fields available in Django admin.
# ABOUTME: Allows authorized staff to manage core CFP configuration.

from django.contrib import admin

from .models import GlobalFormField, Organization, StandardOptionalField

admin.site.register(Organization)
admin.site.register(GlobalFormField)
admin.site.register(StandardOptionalField)
