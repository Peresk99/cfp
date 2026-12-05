# ABOUTME: Defines organization branding and shared proposal fields.
# ABOUTME: Keeps global CFP configuration in the core app.

from typing import Any, Self

from django.core.validators import RegexValidator
from django.db import models
from django.utils.text import slugify

hex_color = RegexValidator(r"\A#[0-9a-fA-F]{6}\Z", "Enter a six-digit hex color such as #ffffff.")


class Organization(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=200, blank=True)
    description = models.TextField(blank=True)
    logo = models.ImageField(upload_to="organization/", blank=True)
    primary_color = models.CharField(max_length=7, default="#000000", validators=[hex_color])
    secondary_color = models.CharField(max_length=7, default="#ffffff", validators=[hex_color])

    class Meta:
        constraints = (models.CheckConstraint(condition=models.Q(id=1), name="core_organization_singleton"),)

    @classmethod
    def get_instance(cls) -> Self:
        organization, _ = cls.objects.get_or_create(pk=1, defaults={"name": "PyTexas"})
        return organization

    def save(self, *args: Any, **kwargs: Any) -> None:
        if not self.slug:
            self.slug = slugify(self.name) or "organization"
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return self.name


class FieldType(models.TextChoices):
    SHORT_TEXT = "short_text", "Short text"
    LONG_TEXT = "long_text", "Long text"
    SINGLE_SELECT = "single_select", "Single select"
    MULTI_SELECT = "multi_select", "Multiple select"
    FILE_UPLOAD = "file_upload", "File upload"


FIELD_TYPE_CHOICES = FieldType.choices


class GlobalFormField(models.Model):
    label = models.CharField(max_length=200, unique=True)
    field_type = models.CharField(max_length=20, choices=FIELD_TYPE_CHOICES)
    is_required = models.BooleanField(default=False)
    options = models.JSONField(default=list, blank=True)
    sort_order = models.IntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("sort_order", "pk")

    def __str__(self) -> str:
        return self.label


class StandardOptionalField(models.Model):
    label = models.CharField(max_length=200, unique=True)
    field_type = models.CharField(max_length=20, choices=FIELD_TYPE_CHOICES)
    options = models.JSONField(default=list, blank=True)
    sort_order = models.IntegerField(default=0)

    class Meta:
        ordering = ("sort_order", "pk")

    def __str__(self) -> str:
        return self.label
