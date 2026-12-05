# ABOUTME: Tests the private withdrawal workflow and audit trail.
# ABOUTME: Covers scoped targets, retries, and confirmation.

from uuid import uuid4

import pytest
from django.test import Client

from reviews.models import StatusChange
from submissions.withdrawal import get_submission_by_token, withdraw_from_meetups
from tests.factories import EventFactory, SubmissionFactory, SubmissionMeetupFactory

pytestmark = pytest.mark.django_db


def test_withdrawal_is_scoped_and_idempotent() -> None:
    proposal = SubmissionFactory.create()
    target = SubmissionMeetupFactory.create(submission=proposal)
    other = SubmissionMeetupFactory.create()
    assert get_submission_by_token(str(proposal.withdrawal_token)) == proposal
    assert get_submission_by_token("invalid") is None
    changes = withdraw_from_meetups(proposal, [target.pk, other.pk, target.pk])
    assert [(change.submission_meetup_id, change.changed_by_id) for change in changes] == [(target.pk, None)]
    assert withdraw_from_meetups(proposal, [target.pk]) == []
    assert StatusChange.objects.count() == 1
    other.refresh_from_db()
    assert other.status == "submitted"


def test_withdraw_event_without_withdrawing_meetup(client: Client) -> None:
    event = EventFactory.create(name="Python Day")
    meetup_target = SubmissionMeetupFactory.create(meetup=event.meetup)
    proposal = meetup_target.submission
    event_target = SubmissionMeetupFactory.create(submission=proposal, event=event)
    url = f"/withdraw/{proposal.withdrawal_token}/"

    response = client.get(url)
    assert response.status_code == 200
    assert b"Python Day" in response.content
    assert "no-store" in response.headers["Cache-Control"]
    assert response.headers["Referrer-Policy"] == "no-referrer"
    assert client.get(f"/withdraw/{uuid4()}/").status_code == 404
    assert client.post(url).status_code == 400

    response = client.post(url, {"target_ids": [event_target.pk]}, follow=True)
    assert response.status_code == 200
    assert b"Withdrawal confirmed" in response.content
    assert b"Python Day" in response.content
    event_target.refresh_from_db()
    meetup_target.refresh_from_db()
    assert event_target.status == "withdrawn"
    assert meetup_target.status == "submitted"
    assert b"disabled" in client.get(url).content


def test_all_targets_can_be_withdrawn(client: Client) -> None:
    proposal = SubmissionFactory.create()
    targets = SubmissionMeetupFactory.create_batch(2, submission=proposal)
    response = client.post(
        f"/withdraw/{proposal.withdrawal_token}/",
        {"target_ids": [target.pk for target in targets]},
        follow=True,
    )
    assert b"All destinations have been withdrawn." in response.content
    assert StatusChange.objects.count() == 2


def test_csrf_and_terminal_state_prevent_withdrawal() -> None:
    target = SubmissionMeetupFactory.create(status="presented")
    url = f"/withdraw/{target.submission.withdrawal_token}/"
    client = Client(enforce_csrf_checks=True)
    assert client.post(url, {"target_ids": [target.pk]}).status_code == 403
    client.get(url)
    response = client.post(
        url,
        {"target_ids": [target.pk]},
        headers={"X-CSRFToken": client.cookies["csrftoken"].value},
    )
    assert response.status_code == 400
    target.refresh_from_db()
    assert target.status == "presented"
    assert not StatusChange.objects.exists()
