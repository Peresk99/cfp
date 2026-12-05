# ABOUTME: Verifies filtered CSV and JSON downloads and their role boundaries.
# ABOUTME: Checks spreadsheet safety and event-specific response scoping.

import csv
from io import StringIO

import pytest
from django.test import Client
from django.utils import timezone

from meetups.models import MeetupOptionalFieldConfig
from submissions.models import SubmissionFieldResponse
from tests.factories import (
    CustomQuestionFactory,
    EventFactory,
    MeetupRoleFactory,
    ReviewFactory,
    StandardOptionalFieldFactory,
    SubmissionMeetupFactory,
)

pytestmark = pytest.mark.django_db


def test_csv_exports_filtered_rows_dynamic_columns_and_safe_cells(client: Client) -> None:
    role = MeetupRoleFactory.create(role="write")
    first = SubmissionMeetupFactory.create(meetup=role.meetup, status="accepted", submission__title="=Testing")
    SubmissionMeetupFactory.create(meetup=role.meetup, status="submitted", submission__title="Testing elsewhere")
    second = SubmissionMeetupFactory.create(meetup=role.meetup, status="accepted", submission__title="Testing more")
    ReviewFactory.create(submission_meetup=first, vote="thumbs_up")
    optional = StandardOptionalFieldFactory.create(label="Experience")
    MeetupOptionalFieldConfig.objects.create(meetup=role.meetup, standard_field=optional)
    SubmissionFieldResponse.objects.create(submission=first.submission, standard_field=optional, value_text="Advanced")
    question = CustomQuestionFactory.create(meetup=role.meetup, label="Audience")
    SubmissionFieldResponse.objects.create(
        submission=second.submission, custom_question=question, value_text="Developers"
    )

    client.force_login(role.user)
    url = f"/dashboard/meetups/{role.meetup.slug}/export/"
    today = timezone.localdate().isoformat()
    response = client.get(
        url, {"format": "csv", "status": "accepted", "q": "testing", "date_from": today, "date_to": today}
    )
    assert response.status_code == 200
    assert response.headers["Content-Type"].startswith("text/csv")
    assert response.headers["Content-Disposition"].endswith('.csv"')
    assert "no-store" in response.headers["Cache-Control"]
    rows = list(csv.DictReader(StringIO(response.content.decode("utf-8-sig"))))
    assert len(rows) == 2
    by_title = {row["Title"]: row for row in rows}
    assert by_title["'=Testing"]["Thumbs Up"] == "1"
    assert by_title["'=Testing"]["Experience"] == "Advanced"
    assert by_title["Testing more"]["Experience"] == ""
    assert by_title["Testing more"]["Audience"] == "Developers"


def test_json_keeps_answers_and_targets_in_scope(client: Client) -> None:
    role = MeetupRoleFactory.create(role="admin")
    event = EventFactory.create(meetup=role.meetup)
    target = SubmissionMeetupFactory.create(event=event, submission__title="Python tests")
    SubmissionMeetupFactory.create(meetup=role.meetup, submission=target.submission)
    foreign = SubmissionMeetupFactory.create(submission=target.submission)
    event_question = CustomQuestionFactory.create(event=event, label="Event track")
    foreign_question = CustomQuestionFactory.create(meetup=foreign.meetup, label="Private question")
    SubmissionFieldResponse.objects.create(
        submission=target.submission, custom_question=event_question, value_text="QA"
    )
    SubmissionFieldResponse.objects.create(
        submission=target.submission, custom_question=foreign_question, value_text="Private"
    )
    SubmissionMeetupFactory.create(meetup=role.meetup, submission__title="Unrelated")
    client.force_login(role.user)
    response = client.get(f"/dashboard/meetups/{role.meetup.slug}/export/", {"format": "json", "q": "Python"})
    assert response.status_code == 200
    assert response.headers["Content-Disposition"].endswith('.json"')
    [proposal] = response.json()["submissions"]
    assert proposal["title"] == target.submission.title
    assert len(proposal["targets"]) == 2
    event_target = next(entry for entry in proposal["targets"] if entry["event"])
    assert event_target["event"]["name"] == event.name
    assert event_target["field_responses"][0]["value"] == "QA"
    assert all(not entry["field_responses"] for entry in proposal["targets"] if not entry["event"])
    assert b"Private" not in response.content
    assert b"withdrawal_token" not in response.content


@pytest.mark.parametrize("format_name", ["csv", "json"])
def test_reviewer_cannot_export_even_with_direct_url(client: Client, format_name: str) -> None:
    role = MeetupRoleFactory.create(role="reviewer")
    client.force_login(role.user)
    response = client.get(f"/dashboard/meetups/{role.meetup.slug}/export/", {"format": format_name})
    assert response.status_code == 403
