# ABOUTME: Generates meetup-scoped CSV and JSON submission downloads.
# ABOUTME: Preserves filtered order and keeps storage paths and withdrawal tokens private.

import csv
import json
from collections import defaultdict
from typing import Any

from django.db.models import Q, QuerySet
from django.http import HttpResponse, JsonResponse
from django.utils.timezone import localdate

from core.models import FieldType, StandardOptionalField
from meetups.models import Meetup, MeetupOptionalFieldConfig
from submissions.models import CustomQuestion, SubmissionFieldResponse, SubmissionMeetup

CSV_COLUMNS = (
    "Title",
    "Speaker Name",
    "Speaker Email",
    "Status",
    "Submitted Date",
    "Scheduled Date",
    "Thumbs Up",
    "Thumbs Down",
    "Event",
)


def scoped_rows(
    meetup: Meetup, queryset: QuerySet[SubmissionMeetup]
) -> list[tuple[SubmissionMeetup, list[SubmissionFieldResponse]]]:
    targets = list(queryset.filter(meetup=meetup))
    grouped: dict[int, list[SubmissionFieldResponse]] = defaultdict(list)
    answers = (
        SubmissionFieldResponse.objects.filter(submission_id__in={target.submission_id for target in targets})
        .filter(Q(custom_question__isnull=True) | Q(custom_question__meetup=meetup))
        .select_related("global_field", "standard_field", "custom_question")
        .order_by("pk")
    )
    for answer in answers:
        grouped[answer.submission_id].append(answer)
    return [
        (
            target,
            [
                answer
                for answer in grouped[target.submission_id]
                if answer.custom_question is None or answer.custom_question.event_id == target.event_id
            ],
        )
        for target in targets
    ]


def csv_safe(value: str | int) -> str | int:
    if isinstance(value, str) and (
        value.startswith(("\t", "\r", "\n")) or value.lstrip().startswith(("=", "+", "-", "@"))
    ):
        return "'" + value
    return value


def _answer_key(answer: SubmissionFieldResponse) -> tuple[str, int]:
    if answer.standard_field_id is not None:
        return ("optional", answer.standard_field_id)
    if answer.custom_question_id is not None:
        return ("custom", answer.custom_question_id)
    assert answer.global_field_id is not None
    return ("global", answer.global_field_id)


def generate_csv(meetup: Meetup, queryset: QuerySet[SubmissionMeetup]) -> HttpResponse:
    rows = scoped_rows(meetup, queryset)
    enabled = MeetupOptionalFieldConfig.get_enabled_fields(meetup).values("pk")
    historical = {answer.standard_field_id for _, answers in rows for answer in answers if answer.standard_field_id}
    optional_fields = StandardOptionalField.objects.filter(Q(pk__in=enabled) | Q(pk__in=historical))
    event_ids = {target.event_id for target, _ in rows if target.event_id is not None}
    historical_questions = {
        answer.custom_question_id for _, answers in rows for answer in answers if answer.custom_question_id
    }
    questions = (
        CustomQuestion.objects.filter(meetup=meetup)
        .filter(
            Q(is_active=True, event__isnull=True)
            | Q(is_active=True, event_id__in=event_ids)
            | Q(pk__in=historical_questions)
        )
        .select_related("event")
    )
    columns = [
        *[(("optional", field.pk), field.label) for field in optional_fields],
        *[
            (("custom", question.pk), f"{question.label} ({question.event.name})" if question.event else question.label)
            for question in questions
        ],
    ]
    used = set(CSV_COLUMNS)
    labels = []
    for (kind, pk), label in columns:
        candidate = label
        while candidate in used:
            candidate = f"{candidate} [{kind} {pk}]"
        labels.append(candidate)
        used.add(candidate)

    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{meetup.slug}-submissions.csv"'
    response.write("\ufeff")
    writer = csv.writer(response)
    writer.writerow([csv_safe(value) for value in (*CSV_COLUMNS, *labels)])

    for target, answers in rows:
        proposal = target.submission
        cells = {
            _answer_key(answer): answer.value_text or ("[Attachment]" if answer.value_file else "")
            for answer in answers
        }
        values = (
            proposal.title,
            proposal.speaker_name,
            proposal.speaker_email,
            target.get_status_display(),
            localdate(proposal.created_at).isoformat(),
            target.scheduled_date.isoformat() if target.scheduled_date else "",
            vars(target)["thumbs_up_count"],
            vars(target)["thumbs_down_count"],
            target.event.name if target.event else "",
            *(cells.get(key, "") for key, _ in columns),
        )
        writer.writerow([csv_safe(value) for value in values])
    return response


def _answer_data(answer: SubmissionFieldResponse) -> dict[str, Any]:
    field = answer.global_field or answer.standard_field or answer.custom_question
    value: Any = answer.value_text
    if field and field.field_type == FieldType.MULTI_SELECT and answer.value_text:
        try:
            parsed = json.loads(answer.value_text)
        except ValueError:
            pass
        else:
            if isinstance(parsed, list):
                value = parsed
    kind, pk = _answer_key(answer)
    return {
        "id": pk,
        "kind": kind,
        "label": field.label if field else "",
        "value": value,
        "has_attachment": bool(answer.value_file),
    }


def generate_json(meetup: Meetup, queryset: QuerySet[SubmissionMeetup]) -> JsonResponse:
    proposals: dict[int, dict[str, Any]] = {}
    for target, answers in scoped_rows(meetup, queryset):
        proposal = target.submission
        entry = proposals.setdefault(
            proposal.pk,
            {
                "id": proposal.pk,
                "title": proposal.title,
                "speaker_name": proposal.speaker_name,
                "speaker_email": proposal.speaker_email,
                "abstract": proposal.abstract,
                "description": proposal.description,
                "speaker_bio": proposal.speaker_bio,
                "submitted_at": proposal.created_at,
                "targets": [],
            },
        )
        event = target.event
        entry["targets"].append(
            {
                "id": target.pk,
                "status": target.status,
                "scheduled_date": target.scheduled_date,
                "votes": {
                    "thumbs_up": vars(target)["thumbs_up_count"],
                    "thumbs_down": vars(target)["thumbs_down_count"],
                },
                "event": {"id": event.pk, "slug": event.slug, "name": event.name} if event else None,
                "field_responses": [_answer_data(answer) for answer in answers],
            }
        )
    response = JsonResponse(
        {
            "meetup": {"id": meetup.pk, "slug": meetup.slug, "name": meetup.name},
            "submissions": list(proposals.values()),
        }
    )
    response["Content-Disposition"] = f'attachment; filename="{meetup.slug}-submissions.json"'
    return response
