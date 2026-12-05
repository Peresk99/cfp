# ABOUTME: Defines the custom proposal questions attached to meetups and events.
# ABOUTME: Validates question scope before the form configuration is saved.

from django.core.exceptions import ValidationError
from django.db import models

from core.models import FIELD_TYPE_CHOICES
from meetups.models import Event, Meetup


class CustomQuestion(models.Model):
    meetup = models.ForeignKey(Meetup, on_delete=models.CASCADE)
    event = models.ForeignKey(Event, on_delete=models.CASCADE, null=True, blank=True)
    label = models.CharField(max_length=200)
    field_type = models.CharField(max_length=20, choices=FIELD_TYPE_CHOICES)
    is_required = models.BooleanField(default=False)
    options = models.JSONField(default=list, blank=True)
    sort_order = models.IntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("sort_order", "pk")

    def clean(self) -> None:
        super().clean()
        event = self.event
        if event is not None and event.meetup_id != self.meetup_id:
            raise ValidationError({"event": "Choose an event from this meetup."})

    def __str__(self) -> str:
        return self.label
