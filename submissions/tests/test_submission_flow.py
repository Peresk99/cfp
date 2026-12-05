# ABOUTME: Tests proposal submission, validation, and confirmation.
# ABOUTME: Covers duplicate targets, closed windows, and CAPTCHA enforcement.

from unittest.mock import patch

import pytest
from django.core.management import call_command
from django.test import Client

from core.models import GlobalFormField
from submissions.models import Submission, SubmissionMeetup
from tests.factories import EventFactory, MeetupFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def proposal_data() -> dict[str, str]:
    call_command("seed_global_fields")
    values = {
        "Name": "Alex Rivera",
        "Email": "alex@example.com",
        "Talk Title": "Testing Django",
        "Abstract": "Testing overview",
        "Description": "A talk about tests",
        "Speaker Bio": "Python developer",
    }
    return {f"global_{field.pk}": values[field.label] for field in GlobalFormField.objects.all()}


def test_multi_submit_and_duplicate_detection(client: Client, proposal_data: dict[str, str]) -> None:
    first = MeetupFactory.create()
    second = MeetupFactory.create()
    response = client.post("/submit/", {**proposal_data, "meetup_ids": [first.pk, second.pk]}, follow=True)
    assert response.status_code == 200
    proposal = Submission.objects.get()
    assert set(SubmissionMeetup.objects.values_list("meetup_id", flat=True)) == {first.pk, second.pk}
    assert f"/withdraw/{proposal.withdrawal_token}/".encode() in response.content

    another = MeetupFactory.create()
    email_key = f"global_{GlobalFormField.objects.get(label='Email').pk}"
    response = client.post(
        "/submit/", {**proposal_data, email_key: "ALEX@example.com", "meetup_ids": [first.pk, another.pk]}
    )
    assert response.status_code == 400
    assert b"already been submitted" in response.content
    assert Submission.objects.count() == 1


def test_missing_fields_and_closed_meetups_are_rejected(client: Client, proposal_data: dict[str, str]) -> None:
    opened = MeetupFactory.create()
    closed = MeetupFactory.create(cfp_mode="time_boxed")
    assert client.post("/submit/", {"meetup_ids": opened.pk}).status_code == 400
    assert client.post("/submit/", proposal_data).status_code == 400
    response = client.post("/submit/", {**proposal_data, "meetup_ids": [opened.pk, closed.pk]})
    assert response.status_code == 400
    assert not Submission.objects.exists()


def test_scoped_routes_use_the_target_from_the_url(client: Client, proposal_data: dict[str, str]) -> None:
    meetup = MeetupFactory.create(slug="tulsa")
    other = MeetupFactory.create()
    event = EventFactory.create(meetup=meetup, slug="python-day")
    data = {**proposal_data, "meetup_ids": other.pk}

    assert client.post("/meetups/tulsa/submit/", data).status_code == 302
    assert client.post("/meetups/tulsa/events/python-day/submit/", data).status_code == 302
    assert set(SubmissionMeetup.objects.values_list("meetup_id", "event_id")) == {
        (meetup.pk, None),
        (meetup.pk, event.pk),
    }


def test_turnstile_rejection_prevents_saving(client: Client, proposal_data: dict[str, str], settings) -> None:
    settings.CAPTCHA_SITE_KEY = "site"
    settings.CAPTCHA_SECRET_KEY = "secret"
    meetup = MeetupFactory.create()
    data = {**proposal_data, "meetup_ids": meetup.pk, "cf-turnstile-response": "example-token"}
    with patch("submissions.captcha.urlopen") as siteverify:
        siteverify.return_value.__enter__.return_value.read.return_value = b'{"success": false}'
        assert client.post("/submit/", data).status_code == 400
    assert not Submission.objects.exists()


def test_dynamic_answers_and_file_are_saved(client: Client, proposal_data: dict[str, str], settings, tmp_path) -> None:
    from django.core.files.uploadedfile import SimpleUploadedFile

    from meetups.models import MeetupOptionalFieldConfig
    from submissions.models import FileUpload, SubmissionFieldResponse
    from tests.factories import CustomQuestionFactory, StandardOptionalFieldFactory

    settings.MEDIA_ROOT = tmp_path
    meetup = MeetupFactory.create()
    optional = StandardOptionalFieldFactory.create(label="Headshot", field_type="file_upload")
    MeetupOptionalFieldConfig.objects.create(meetup=meetup, standard_field=optional)
    question = CustomQuestionFactory.create(
        meetup=meetup,
        label="Experience",
        field_type="single_select",
        is_required=True,
        options=["Beginner", "Advanced"],
    )
    data = {**proposal_data, "meetup_ids": meetup.pk}
    assert client.post("/submit/", {**data, f"custom_{question.pk}": "Unknown"}).status_code == 400
    assert not Submission.objects.exists()

    data = {
        **data,
        f"custom_{question.pk}": "Beginner",
        f"optional_{optional.pk}": SimpleUploadedFile("headshot.jpg", b"example file"),
    }
    assert client.post("/submit/", data).status_code == 302
    assert SubmissionFieldResponse.objects.get(custom_question=question).value_text == "Beginner"
    upload = FileUpload.objects.get()
    assert upload.original_filename == "headshot.jpg"
    assert upload.file.name == upload.field_response.value_file.name
    assert (tmp_path / upload.file.name).read_bytes() == b"example file"
