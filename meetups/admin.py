# ABOUTME: Registers meetup and event configuration in Django admin.
# ABOUTME: Exposes the optional field settings for each meetup.

from django.contrib import admin

from .models import Event, Meetup, MeetupOptionalFieldConfig

admin.site.register(Meetup)
admin.site.register(Event)
admin.site.register(MeetupOptionalFieldConfig)
