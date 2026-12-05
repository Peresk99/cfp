# ABOUTME: Tests the organizer submission filters and table boundaries.
# ABOUTME: Verifies sorting, pagination, and controls for each permission level.

from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from dashboard.filters import filter_submissions
from submissions.models import Submission
from tests.factories import MeetupRoleFactory, ReviewFactory, SubmissionMeetupFactory

pytestmark = pytest.mark.django_db


def test_filters_stay_scoped_and_combine_search_status_and_dates() -> None:
    target = SubmissionMeetupFactory.create(submission__title="Django Testing", status="accepted")
    older = SubmissionMeetupFactory.create(
        meetup=target.meetup, submission__title="Django Internals", status="accepted"
    )
    Submission.objects.filter(pk=older.submission_id).update(created_at=timezone.now() - timedelta(days=5))
    draft = SubmissionMeetupFactory.create(meetup=target.meetup, submission__speaker_name="Django Developer")
    SubmissionMeetupFactory.create(submission__title="Django Elsewhere")

    assert set(filter_submissions(target.meetup, {})) == {target, older, draft}
    assert set(filter_submissions(target.meetup, {"q": "dJAnGo"})) == {target, older, draft}
    assert list(filter_submissions(target.meetup, {"q": "developer"})) == [draft]
    date = timezone.localdate().isoformat()
    params = {"q": "django", "status": "accepted", "date_from": date, "date_to": date}
    assert list(filter_submissions(target.meetup, params)) == [target]


def test_sorts_by_date_title_and_net_votes() -> None:
    first = SubmissionMeetupFactory.create(submission__title="Zoo")
    second = SubmissionMeetupFactory.create(meetup=first.meetup, submission__title="Alpha")
    ReviewFactory.create(submission_meetup=first, vote="thumbs_up")
    ReviewFactory.create(submission_meetup=second, vote="thumbs_down")

    assert list(filter_submissions(first.meetup, {"sort_by": "oldest"})) == [first, second]
    assert list(filter_submissions(first.meetup, {"sort_by": "newest"})) == [second, first]
    assert list(filter_submissions(first.meetup, {"sort_by": "title"})) == [second, first]
    by_votes = list(filter_submissions(first.meetup, {"sort_by": "votes"}))
    assert by_votes == [first, second]
    assert vars(by_votes[0])["thumbs_up_count"] == 1
    assert vars(by_votes[1])["thumbs_down_count"] == 1


@pytest.mark.parametrize(
    ("role", "can_write"), [("read", False), ("reviewer", False), ("write", True), ("admin", True)]
)
def test_table_controls_and_fragment(client: Client, role: str, can_write: bool) -> None:
    assignment = MeetupRoleFactory.create(meetup__slug="tulsa", role=role)
    target = SubmissionMeetupFactory.create(meetup=assignment.meetup, submission__title="Testing PyTexas")
    ReviewFactory.create(submission_meetup=target, vote="thumbs_up")
    SubmissionMeetupFactory.create(meetup=assignment.meetup, submission__title="Other proposal")
    url = "/dashboard/meetups/tulsa/"
    assert client.get(url, headers={"HX-Request": "true"}).status_code == 302
    client.force_login(assignment.user)

    response = client.get(url)
    assert response.status_code == 200
    assert b"Testing PyTexas" in response.content
    assert b"1 up" in response.content
    assert (b'name="target_ids"' in response.content) is can_write
    assert (b"Export submissions" in response.content) is can_write

    fragment = client.get(url, {"q": "Testing"}, headers={"HX-Request": "true"})
    assert b"Testing PyTexas" in fragment.content
    assert b"Other proposal" not in fragment.content
    assert b"<!doctype" not in fragment.content.lower()
    assert "HX-Request" in fragment.headers["Vary"]


def test_table_paginates_and_preserves_query(client: Client) -> None:
    assignment = MeetupRoleFactory.create(meetup__slug="tulsa")
    SubmissionMeetupFactory.create_batch(26, meetup=assignment.meetup)
    client.force_login(assignment.user)
    url = "/dashboard/meetups/tulsa/"
    first_page = client.get(url, {"sort_by": "title"})
    assert first_page.content.count(b"data-submission-row") == 25
    assert b"sort_by=title&amp;page=2" in first_page.content
    assert client.get(url, {"sort_by": "title", "page": "2"}).content.count(b"data-submission-row") == 1
