# ABOUTME: Tests dashboard proposal detail, review actions, and attachment access.
# ABOUTME: Checks that write operations and private answers stay scoped to the selected meetup.

from datetime import date

import pytest
from django.core.files.base import ContentFile
from django.http import FileResponse
from django.test import Client

from core.models import StandardOptionalField
from reviews.models import Note, Review, StatusChange
from submissions.models import FileUpload, SubmissionFieldResponse
from tests.factories import CustomQuestionFactory, MeetupRoleFactory, SubmissionMeetupFactory

pytestmark = pytest.mark.django_db


def detail_url(target) -> str:
    return f"/dashboard/meetups/{target.meetup.slug}/submissions/{target.pk}/"


def test_detail_scopes_private_answers_and_reviews(client: Client) -> None:
    assignment = MeetupRoleFactory.create(role="write")
    target = SubmissionMeetupFactory.create(meetup=assignment.meetup)
    other = SubmissionMeetupFactory.create(submission=target.submission, meetup__name="Other Python")
    question = CustomQuestionFactory.create(meetup=target.meetup, label="Audience")
    other_question = CustomQuestionFactory.create(meetup=other.meetup)
    SubmissionFieldResponse.objects.create(
        submission=target.submission, custom_question=question, value_text="Local answer"
    )
    SubmissionFieldResponse.objects.create(
        submission=target.submission, custom_question=other_question, value_text="Private answer"
    )
    Note.objects.create(submission_meetup=other, author=assignment.user, body="Private note")
    client.force_login(assignment.user)

    response = client.get(detail_url(target))
    assert response.status_code == 200
    assert target.submission.abstract.encode() in response.content
    assert b"Other Python" in response.content
    assert b"Local answer" in response.content
    assert b"Private answer" not in response.content
    assert b"Private note" not in response.content
    assert client.get(detail_url(other)).status_code == 403
    assert client.get(f"/dashboard/meetups/{target.meetup.slug}/submissions/{other.pk}/").status_code == 404


def test_reviewer_votes_and_notes_but_cannot_change_status(client: Client) -> None:
    assignment = MeetupRoleFactory.create(role="reviewer")
    target = SubmissionMeetupFactory.create(meetup=assignment.meetup)
    url = detail_url(target)
    client.force_login(assignment.user)

    first = client.post(url + "vote/", {"vote": "thumbs_up"}, headers={"HX-Request": "true"})
    assert first.status_code == 200
    assert assignment.user.username.encode() in first.content
    second = client.post(url + "vote/", {"vote": "thumbs_down"}, headers={"HX-Request": "true"})
    assert b"1 down" in second.content
    assert Review.objects.get().vote == "thumbs_down"
    assert client.post(url + "notes/", {"body": " "}).status_code == 400
    assert client.post(url + "notes/", {"body": "First note"}).status_code == 302
    assert client.post(url + "notes/", {"body": "Second note"}).status_code == 302
    assert list(Note.objects.values_list("body", flat=True)) == ["First note", "Second note"]
    assert client.post(url + "status/", {"new_status": "under_review"}).status_code == 403


def test_read_access_cannot_mutate_review(client: Client) -> None:
    assignment = MeetupRoleFactory.create(role="read")
    target = SubmissionMeetupFactory.create(meetup=assignment.meetup)
    client.force_login(assignment.user)
    url = detail_url(target)
    assert b"Add note" not in client.get(url).content
    assert client.post(url + "vote/", {"vote": "thumbs_up"}).status_code == 403
    assert client.post(url + "notes/", {"body": "No access"}).status_code == 403


def test_scheduling_requires_date_and_records_audit(client: Client) -> None:
    assignment = MeetupRoleFactory.create(role="write")
    target = SubmissionMeetupFactory.create(meetup=assignment.meetup, status="speaker_accepted")
    client.force_login(assignment.user)
    url = detail_url(target)
    assert client.post(url + "status/", {"new_status": "presented"}).status_code == 400
    assert client.post(url + "status/", {"new_status": "scheduled"}).status_code == 400
    response = client.post(
        url + "status/", {"new_status": "scheduled", "scheduled_date": "2027-01-15"}, headers={"HX-Request": "true"}
    )
    assert response.status_code == 200
    assert b"Scheduled" in response.content
    target.refresh_from_db()
    assert target.scheduled_date == date(2027, 1, 15)
    assert StatusChange.objects.get().changed_by == assignment.user


def test_download_is_scoped_and_served_as_attachment(client: Client, settings, tmp_path) -> None:
    settings.MEDIA_ROOT = tmp_path
    assignment = MeetupRoleFactory.create(role="read")
    target = SubmissionMeetupFactory.create(meetup=assignment.meetup)
    field = StandardOptionalField.objects.create(label="Headshot", field_type="file_upload")
    answer = SubmissionFieldResponse.objects.create(submission=target.submission, standard_field=field)
    answer.value_file.save("headshot.jpg", ContentFile(b"example"))
    FileUpload.objects.create(
        submission=target.submission,
        field_response=answer,
        file=answer.value_file.name,
        original_filename="headshot.jpg",
    )

    client.force_login(assignment.user)
    url = detail_url(target) + f"files/{answer.pk}/"
    response = client.get(url)
    assert response.status_code == 200
    assert response.headers["Content-Disposition"] == 'attachment; filename="headshot.jpg"'
    assert isinstance(response, FileResponse)
    assert b"".join(response.streaming_content) == b"example"
    response.close()
    assert client.get(detail_url(target)).status_code == 200
    assert url.encode() in client.get(detail_url(target)).content
    unrelated = SubmissionMeetupFactory.create(meetup=assignment.meetup)
    assert client.get(detail_url(unrelated) + f"files/{answer.pk}/").status_code == 404
