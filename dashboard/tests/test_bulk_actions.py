# ABOUTME: Tests the scoped bulk status endpoint and per-target audit behavior.
# ABOUTME: Verifies invalid, unauthorized, and cross-meetup selections.

import pytest
from django.test import Client

from reviews.models import StatusChange
from tests.factories import MeetupRoleFactory, SubmissionMeetupFactory

pytestmark = pytest.mark.django_db


def bulk_url(assignment) -> str:
    return f"/dashboard/meetups/{assignment.meetup.slug}/bulk/"


def test_bulk_change_updates_each_target_and_records_audits(client: Client) -> None:
    assignment = MeetupRoleFactory.create(role="write")
    first, second = SubmissionMeetupFactory.create_batch(2, meetup=assignment.meetup)
    client.force_login(assignment.user)
    response = client.post(
        bulk_url(assignment) + "?status=under_review",
        {"target_ids": [first.pk, second.pk, first.pk], "new_status": "under_review"},
        headers={"HX-Request": "true"},
    )
    assert response.status_code == 200
    assert b"2 changed" in response.content
    assert response.content.count(b"data-submission-row") == 2
    assert set(
        StatusChange.objects.filter(changed_by=assignment.user).values_list("submission_meetup_id", flat=True)
    ) == {
        first.pk,
        second.pk,
    }
    for target in (first, second):
        target.refresh_from_db()
        assert target.status == "under_review"


def test_invalid_and_out_of_scope_targets_are_skipped(client: Client) -> None:
    assignment = MeetupRoleFactory.create(role="write")
    valid = SubmissionMeetupFactory.create(meetup=assignment.meetup)
    terminal = SubmissionMeetupFactory.create(meetup=assignment.meetup, status="presented", submission__title="Done")
    foreign = SubmissionMeetupFactory.create(submission__title="Private proposal")
    client.force_login(assignment.user)
    response = client.post(
        bulk_url(assignment),
        {"target_ids": [valid.pk, terminal.pk, foreign.pk], "new_status": "under_review"},
    )
    assert response.status_code == 200
    assert b"1 changed" in response.content
    assert b"2 skipped" in response.content
    assert b"Unavailable submission" in response.content
    assert b"Private proposal" not in response.content
    assert StatusChange.objects.count() == 1
    foreign.refresh_from_db()
    assert foreign.status == "submitted"


def test_bulk_requires_write_access_and_selection(client: Client) -> None:
    assignment = MeetupRoleFactory.create(role="reviewer")
    client.force_login(assignment.user)
    assert client.post(bulk_url(assignment), {"new_status": "under_review"}).status_code == 403
    assignment.role = "write"
    assignment.save()
    response = client.post(bulk_url(assignment), {"new_status": "under_review"})
    assert response.status_code == 400
    assert b"Select at least one submission" in response.content


def test_bulk_schedule_requires_date(client: Client) -> None:
    assignment = MeetupRoleFactory.create(role="write")
    target = SubmissionMeetupFactory.create(meetup=assignment.meetup, status="speaker_accepted")
    client.force_login(assignment.user)
    data = {"target_ids": target.pk, "new_status": "scheduled"}
    assert client.post(bulk_url(assignment), data).status_code == 400
    assert client.post(bulk_url(assignment), {**data, "scheduled_date": "2027-01-15"}).status_code == 200
    target.refresh_from_db()
    assert target.scheduled_date.isoformat() == "2027-01-15"
