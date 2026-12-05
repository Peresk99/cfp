# ABOUTME: Assembles the configured fields for public proposal forms.
# ABOUTME: Deduplicates shared fields and keeps custom questions grouped by meetup.

from collections.abc import Iterable
from typing import TypedDict

from core.models import StandardOptionalField
from meetups.models import Event, Meetup, MeetupOptionalFieldConfig

from .models import CustomQuestion


class DynamicFields(TypedDict):
    optional_fields: list[StandardOptionalField]
    custom_questions: dict[int, list[CustomQuestion]]


def get_open_meetups(meetup_ids: Iterable[int] | None = None) -> list[Meetup]:
    meetups = Meetup.objects.filter(is_active=True)
    if meetup_ids is not None:
        meetups = meetups.filter(pk__in=meetup_ids)
    return [meetup for meetup in meetups if meetup.cfp_is_open]


def get_dynamic_fields(meetup_ids: Iterable[int]) -> DynamicFields:
    meetup_ids = list(meetup_ids)
    optional_ids = MeetupOptionalFieldConfig.objects.filter(meetup_id__in=meetup_ids, is_enabled=True).values(
        "standard_field_id"
    )
    questions = (
        CustomQuestion.objects.filter(meetup_id__in=meetup_ids, event__isnull=True, is_active=True)
        .select_related("meetup")
        .order_by("meetup__name", "meetup_id", "sort_order", "pk")
    )
    grouped: dict[int, list[CustomQuestion]] = {}
    for question in questions:
        grouped.setdefault(question.meetup_id, []).append(question)
    return {
        "optional_fields": list(StandardOptionalField.objects.filter(pk__in=optional_ids)),
        "custom_questions": grouped,
    }


def get_event_fields(event: Event) -> DynamicFields:
    return {
        "optional_fields": list(MeetupOptionalFieldConfig.get_enabled_fields(event.meetup)),
        "custom_questions": {
            event.meetup_id: list(CustomQuestion.objects.filter(event=event, meetup=event.meetup, is_active=True))
        },
    }
