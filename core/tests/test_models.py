# ABOUTME: Tests organization settings and shared proposal field behavior.
# ABOUTME: Covers singleton enforcement and field ordering.

import pytest
from django.db import IntegrityError, transaction

from core.models import Organization, StandardOptionalField

pytestmark = pytest.mark.django_db


def test_organization_is_a_singleton() -> None:
    organization = Organization.get_instance()
    assert Organization.get_instance() == organization
    with pytest.raises(IntegrityError), transaction.atomic():
        Organization.objects.create(pk=2, name="Another organization")


def test_organization_generates_slug() -> None:
    organization = Organization.objects.create(name="PyTexas Community")
    assert organization.slug == "pytexas-community"


def test_optional_fields_are_ordered() -> None:
    StandardOptionalField.objects.create(label="Second", field_type="short_text", sort_order=20)
    StandardOptionalField.objects.create(label="First", field_type="short_text", sort_order=10)
    assert list(StandardOptionalField.objects.values_list("label", flat=True)) == ["First", "Second"]
