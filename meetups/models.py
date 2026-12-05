# ABOUTME: Models meetups, events, and their CFP configuration.
# ABOUTME: Resolves CFP availability and inherited organization branding.

from django.db import models
from django.db.models.fields.files import ImageFieldFile
from django.utils import timezone
from django.utils.functional import cached_property

from core.models import Organization, StandardOptionalField, hex_color


class Meetup(models.Model):
    class CFPMode(models.TextChoices):
        YEAR_ROUND = "year_round", "Year round"
        TIME_BOXED = "time_boxed", "Time boxed"

    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=200, unique=True)
    description = models.TextField(blank=True)
    logo = models.ImageField(upload_to="meetups/", blank=True)
    primary_color = models.CharField(max_length=7, blank=True, validators=[hex_color])
    secondary_color = models.CharField(max_length=7, blank=True, validators=[hex_color])
    is_active = models.BooleanField(default=True)
    cfp_mode = models.CharField(max_length=12, choices=CFPMode.choices, default=CFPMode.YEAR_ROUND)
    cfp_open_date = models.DateTimeField(blank=True, null=True)
    cfp_close_date = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("name", "pk")

    @property
    def cfp_is_open(self) -> bool:
        if not self.is_active:
            return False
        if self.cfp_mode == self.CFPMode.YEAR_ROUND:
            return True
        if self.cfp_mode != self.CFPMode.TIME_BOXED or self.cfp_open_date is None or self.cfp_close_date is None:
            return False
        return self.cfp_open_date <= timezone.now() < self.cfp_close_date

    @cached_property
    def _organization_branding(self) -> Organization:
        return Organization.objects.first() or Organization()

    @property
    def effective_logo(self) -> ImageFieldFile:
        return self.logo or self._organization_branding.logo

    @property
    def effective_primary_color(self) -> str:
        return self.primary_color or self._organization_branding.primary_color

    @property
    def effective_secondary_color(self) -> str:
        return self.secondary_color or self._organization_branding.secondary_color

    def __str__(self) -> str:
        return self.name


class Event(models.Model):
    meetup = models.ForeignKey(Meetup, on_delete=models.CASCADE, related_name="events")
    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=200)
    description = models.TextField(blank=True)
    date = models.DateField()
    cfp_open_date = models.DateTimeField()
    cfp_close_date = models.DateTimeField()
    is_archived = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = (models.UniqueConstraint(fields=("meetup", "slug"), name="meetups_unique_event_slug"),)

    @property
    def cfp_is_open(self) -> bool:
        return (
            self.meetup.is_active
            and not self.is_archived
            and self.cfp_open_date <= timezone.now() < self.cfp_close_date
        )

    def __str__(self) -> str:
        return self.name


class MeetupOptionalFieldConfig(models.Model):
    meetup = models.ForeignKey(Meetup, on_delete=models.CASCADE)
    standard_field = models.ForeignKey(StandardOptionalField, on_delete=models.CASCADE)
    is_enabled = models.BooleanField(default=True)

    class Meta:
        constraints = (
            models.UniqueConstraint(fields=("meetup", "standard_field"), name="meetups_unique_optional_field"),
        )

    @classmethod
    def get_enabled_fields(cls, meetup: Meetup) -> models.QuerySet[StandardOptionalField]:
        field_ids = cls.objects.filter(meetup=meetup, is_enabled=True).values("standard_field_id")
        return StandardOptionalField.objects.filter(pk__in=field_ids)
