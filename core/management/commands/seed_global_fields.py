# ABOUTME: Installs the default global and optional proposal fields.
# ABOUTME: Preserves existing field configuration on subsequent runs.

from typing import Any

from django.core.management.base import BaseCommand
from django.db import transaction

from core.models import FieldType, GlobalFormField, StandardOptionalField

GLOBAL_FIELDS = (
    ("Name", FieldType.SHORT_TEXT),
    ("Email", FieldType.SHORT_TEXT),
    ("Talk Title", FieldType.SHORT_TEXT),
    ("Abstract", FieldType.LONG_TEXT),
    ("Description", FieldType.LONG_TEXT),
    ("Speaker Bio", FieldType.LONG_TEXT),
)

OPTIONAL_FIELDS: tuple[tuple[str, FieldType, list[str]], ...] = (
    ("Talk Length", FieldType.SINGLE_SELECT, ["15 min", "30 min", "45 min", "60 min"]),
    ("Experience Level", FieldType.SINGLE_SELECT, ["Beginner", "Intermediate", "Advanced"]),
    ("Speaker Headshot", FieldType.FILE_UPLOAD, []),
    ("Speaker Links", FieldType.SHORT_TEXT, []),
    ("Prior Speaking Experience", FieldType.LONG_TEXT, []),
)


class Command(BaseCommand):
    help = "Create missing default global and optional proposal fields."

    @transaction.atomic
    def handle(self, *args: Any, **options: Any) -> None:
        for order, (label, field_type) in enumerate(GLOBAL_FIELDS, start=1):
            GlobalFormField.objects.get_or_create(
                label=label,
                defaults={"field_type": field_type, "is_required": True, "sort_order": order},
            )

        for order, (label, field_type, choices) in enumerate(OPTIONAL_FIELDS, start=1):
            StandardOptionalField.objects.get_or_create(
                label=label,
                defaults={"field_type": field_type, "options": choices, "sort_order": order},
            )

        self.stdout.write(self.style.SUCCESS("Default proposal fields are ready."))
