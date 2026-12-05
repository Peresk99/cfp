# ABOUTME: Saves a proposal, its targets, and its answers as one operation.
# ABOUTME: Rechecks target availability and duplicates before writing records.

import json
from collections.abc import Iterable, Mapping
from uuid import uuid4

from django.core.exceptions import ValidationError
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import UploadedFile
from django.db import models, transaction

from core.models import GlobalFormField
from meetups.models import Event, Meetup

from .form_assembly import get_dynamic_fields, get_event_fields
from .models import FileUpload, Submission, SubmissionFieldResponse, SubmissionMeetup
from .validation import detect_duplicate, validate_cfp_open

PROPOSAL_FIELDS = {
    "name": "speaker_name",
    "email": "speaker_email",
    "talk title": "title",
    "abstract": "abstract",
    "description": "description",
    "speaker bio": "speaker_bio",
}


def create_submission(
    form_data: Mapping[str, object], meetup_ids: Iterable[int], event_id: int | None = None
) -> Submission:
    target_ids = set(meetup_ids)
    if not target_ids:
        raise ValidationError("Choose at least one meetup.")

    stored_files: list[str] = []
    try:
        with transaction.atomic():
            meetups = list(Meetup.objects.select_for_update().filter(pk__in=target_ids).order_by("pk"))
            if len(meetups) != len(target_ids):
                raise ValidationError("One or more selected meetups are unavailable.")

            event = None
            if event_id is not None:
                event = Event.objects.select_for_update().filter(pk=event_id).first()
                if event is None or len(meetups) != 1:
                    raise ValidationError("Choose a valid event.")
            for meetup in meetups:
                validate_cfp_open(meetup, event)

            global_fields = list(GlobalFormField.objects.filter(is_active=True))
            proposal = Submission()
            for config in global_fields:
                attribute = PROPOSAL_FIELDS.get(config.label.strip().casefold())
                value = form_data.get(f"global_{config.pk}")
                if attribute and isinstance(value, str):
                    setattr(proposal, attribute, value)
            proposal.full_clean()
            for meetup in meetups:
                if detect_duplicate(proposal.speaker_email, proposal.title, meetup.pk, event_id):
                    raise ValidationError(
                        f"This talk has already been submitted to {event.name if event else meetup.name}."
                    )

            proposal.save()
            for meetup in meetups:
                SubmissionMeetup.objects.create(submission=proposal, meetup=meetup, event=event)

            fields = get_event_fields(event) if event else get_dynamic_fields(target_ids)
            responses: dict[str, dict[str, models.Model]] = {
                **{f"global_{field.pk}": {"global_field": field} for field in global_fields},
                **{f"optional_{field.pk}": {"standard_field": field} for field in fields["optional_fields"]},
                **{
                    f"custom_{field.pk}": {"custom_question": field}
                    for group in fields["custom_questions"].values()
                    for field in group
                },
            }
            for key, field_reference in responses.items():
                value = form_data.get(key)
                if value in (None, "", []):
                    continue

                response = SubmissionFieldResponse(submission=proposal, **field_reference)
                if isinstance(value, UploadedFile):
                    stored_name = default_storage.save(f"uploads/{uuid4().hex}", value)
                    stored_files.append(stored_name)
                    response.value_file.name = stored_name
                    response.save()
                    FileUpload.objects.create(
                        submission=proposal,
                        field_response=response,
                        file=stored_name,
                        original_filename=value.name or "upload",
                    )
                else:
                    response.value_text = json.dumps(value) if isinstance(value, list) else str(value)
                    response.save()
    except Exception:
        for path in stored_files:
            default_storage.delete(path)
        raise
    return proposal
