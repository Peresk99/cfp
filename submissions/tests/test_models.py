# ABOUTME: Tests proposal storage and meetup targeting constraints.
# ABOUTME: Covers withdrawal tokens, field responses, and upload ownership.

from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.models import GlobalFormField, StandardOptionalField
from meetups.models import Event, Meetup
from submissions.models import FileUpload, Submission, SubmissionFieldResponse, SubmissionMeetup

pytestmark = pytest.mark.django_db


@pytest.fixture
def proposal() -> Submission:
    return Submission.objects.create(
        speaker_name="Alex Rivera",
        speaker_email="alex@example.com",
        title="Testing Django Apps",
        abstract="A short overview.",
        description="Testing a proposal workflow.",
        speaker_bio="Alex builds Python apps.",
    )


def test_withdrawal_token_is_unique(proposal: Submission) -> None:
    assert proposal.withdrawal_token.version == 4
    assert str(proposal) == "Testing Django Apps by Alex Rivera"
    with pytest.raises(IntegrityError), transaction.atomic():
        Submission.objects.create(withdrawal_token=proposal.withdrawal_token)


@pytest.mark.parametrize("event_target", [False, True])
def test_duplicate_target_is_rejected(proposal: Submission, event_target: bool) -> None:
    meetup = Meetup.objects.create(name="Tulsa Python", slug="tulsa")
    event = None
    if event_target:
        now = timezone.now()
        event = Event.objects.create(
            meetup=meetup,
            name="Python Day",
            slug="python-day",
            date=now.date(),
            cfp_open_date=now,
            cfp_close_date=now + timedelta(days=1),
        )

    target = SubmissionMeetup.objects.create(submission=proposal, meetup=meetup, event=event)
    assert target.status == "submitted"
    assert target.scheduled_date is None
    with pytest.raises(IntegrityError), transaction.atomic():
        SubmissionMeetup.objects.create(submission=proposal, meetup=meetup, event=event)


def test_response_requires_exactly_one_field(proposal: Submission) -> None:
    response = SubmissionFieldResponse(submission=proposal, value_text="30 minutes")
    with pytest.raises(ValidationError, match="exactly one"):
        response.save()

    response.standard_field = StandardOptionalField.objects.create(label="Talk Length", field_type="single_select")
    response.save()
    response.refresh_from_db()
    assert response.value_text == "30 minutes"

    response.global_field = GlobalFormField.objects.create(label="Name", field_type="short_text")
    with pytest.raises(ValidationError, match="exactly one"):
        response.save()


def test_upload_tracks_original_filename_and_proposal(proposal: Submission) -> None:
    field = StandardOptionalField.objects.create(label="Headshot", field_type="file_upload")
    response = SubmissionFieldResponse.objects.create(
        submission=proposal, standard_field=field, value_file="submissions/headshot.jpg"
    )
    upload = FileUpload.objects.create(
        submission=proposal, field_response=response, file="uploads/headshot.jpg", original_filename="headshot.jpg"
    )
    upload.refresh_from_db()
    assert upload.original_filename == "headshot.jpg"
    assert upload.field_response.value_file.name == "submissions/headshot.jpg"

    upload.submission = Submission.objects.create(speaker_name="Another Speaker")
    with pytest.raises(ValidationError, match="same submission"):
        upload.save()
