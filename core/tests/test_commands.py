# ABOUTME: Tests the command that seeds shared proposal fields.
# ABOUTME: Verifies repeated runs preserve administrator edits.

import pytest
from django.core.management import call_command

from core.models import GlobalFormField, StandardOptionalField


@pytest.mark.django_db
def test_seed_global_fields_is_idempotent() -> None:
    call_command("seed_global_fields")
    GlobalFormField.objects.filter(label="Name").update(is_active=False)
    call_command("seed_global_fields")

    assert list(GlobalFormField.objects.values_list("label", flat=True)) == [
        "Name",
        "Email",
        "Talk Title",
        "Abstract",
        "Description",
        "Speaker Bio",
    ]
    assert GlobalFormField.objects.filter(is_required=True).count() == 6
    assert not GlobalFormField.objects.get(label="Name").is_active
    assert StandardOptionalField.objects.count() == 5
    assert StandardOptionalField.objects.get(label="Talk Length").options == ["15 min", "30 min", "45 min", "60 min"]
    assert StandardOptionalField.objects.get(label="Experience Level").options == [
        "Beginner",
        "Intermediate",
        "Advanced",
    ]
