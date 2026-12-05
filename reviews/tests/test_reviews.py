# ABOUTME: Tests vote uniqueness, note order, and audited transitions.
# ABOUTME: Checks stale objects and failed audit writes leave the database consistent.

from datetime import date
from unittest.mock import patch

import pytest
from django.db import IntegrityError, transaction

from meetups.models import Meetup
from reviews.models import Note, Review, StatusChange, vote_summary
from reviews.transitions import VALID_TRANSITIONS, is_valid_transition, transition_status
from submissions.models import Submission, SubmissionMeetup, SubmissionStatus
from users.models import CustomUser

pytestmark = pytest.mark.django_db


@pytest.fixture
def target() -> SubmissionMeetup:
    proposal = Submission.objects.create(
        speaker_name="Alex Rivera",
        speaker_email="alex@example.com",
        title="Testing Django Apps",
        abstract="Overview",
        description="Talk description",
        speaker_bio="Python developer",
    )
    meetup = Meetup.objects.create(name="Tulsa Python", slug="tulsa")
    return SubmissionMeetup.objects.create(submission=proposal, meetup=meetup)


@pytest.fixture
def reviewer() -> CustomUser:
    return CustomUser.objects.create_user(username="reviewer")


def test_status_rules() -> None:
    assert set(VALID_TRANSITIONS) == set(SubmissionStatus.values)
    for old, new in (
        ("submitted", "under_review"),
        ("under_review", "accepted"),
        ("under_review", "rejected"),
        ("under_review", "waitlisted"),
        ("rejected", "under_review"),
        ("waitlisted", "accepted"),
        ("accepted", "email_sent"),
        ("email_sent", "speaker_accepted"),
        ("speaker_accepted", "scheduled"),
        ("scheduled", "presented"),
        ("scheduled", "withdrawn"),
    ):
        assert is_valid_transition(old, new)

    assert not is_valid_transition("submitted", "presented")
    assert not is_valid_transition("presented", "submitted")
    assert not is_valid_transition("withdrawn", "under_review")


def test_transition_uses_current_status_and_records_actor(target: SubmissionMeetup, reviewer: CustomUser) -> None:
    stale = SubmissionMeetup.objects.get(pk=target.pk)
    audit = transition_status(target, "under_review", reviewer)

    assert (audit.old_status, audit.new_status, audit.changed_by) == ("submitted", "under_review", reviewer)
    with pytest.raises(ValueError, match="Cannot change"):
        transition_status(stale, "under_review", reviewer)
    stale.refresh_from_db()
    assert stale.status == target.status == "under_review"
    assert StatusChange.objects.count() == 1


def test_scheduling_requires_date(target: SubmissionMeetup, reviewer: CustomUser) -> None:
    for status in ("under_review", "accepted", "email_sent", "speaker_accepted"):
        transition_status(target, status, reviewer)

    with pytest.raises(ValueError, match="scheduled date"):
        transition_status(target, "scheduled", reviewer)
    target.refresh_from_db()
    assert target.status == "speaker_accepted"

    scheduled_date = date(2027, 1, 15)
    transition_status(target, "scheduled", reviewer, scheduled_date)
    target.refresh_from_db()
    assert target.scheduled_date == scheduled_date


def test_audit_failure_rolls_back_status(target: SubmissionMeetup, reviewer: CustomUser) -> None:
    with (
        patch("reviews.transitions.StatusChange.objects.create", side_effect=IntegrityError("audit write failed")),
        pytest.raises(IntegrityError),
    ):
        transition_status(target, "under_review", reviewer)
    target.refresh_from_db()
    assert target.status == "submitted"
    assert not StatusChange.objects.exists()


def test_votes_are_unique_and_counted_per_target(target: SubmissionMeetup, reviewer: CustomUser) -> None:
    assert vote_summary(target) == {"thumbs_up": 0, "thumbs_down": 0}
    Review.objects.create(submission_meetup=target, reviewer=reviewer, vote="thumbs_up")
    with pytest.raises(IntegrityError), transaction.atomic():
        Review.objects.create(submission_meetup=target, reviewer=reviewer, vote="thumbs_down")
    other = CustomUser.objects.create_user(username="other")
    Review.objects.create(submission_meetup=target, reviewer=other, vote="thumbs_down")
    assert vote_summary(target) == {"thumbs_up": 1, "thumbs_down": 1}


def test_notes_display_in_chronological_order(target: SubmissionMeetup, reviewer: CustomUser) -> None:
    Note.objects.create(submission_meetup=target, author=reviewer, body="First note")
    Note.objects.create(submission_meetup=target, author=reviewer, body="Second note")
    assert list(Note.objects.filter(submission_meetup=target).values_list("body", flat=True)) == [
        "First note",
        "Second note",
    ]
