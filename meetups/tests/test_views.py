# ABOUTME: Tests public meetup and event visibility and CFP status.
# ABOUTME: Checks that direct links respect meetup and event scope.

from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from core.models import Organization
from tests.factories import EventFactory, MeetupFactory, OrganizationFactory

pytestmark = pytest.mark.django_db


def test_meetup_shows_status_and_inherits_branding(client: Client) -> None:
    OrganizationFactory.create(primary_color="#123456")
    MeetupFactory.create(name="Tulsa Python", slug="tulsa", description="Monthly Python talks", cfp_mode="time_boxed")
    response = client.get("/meetups/tulsa/")
    assert response.status_code == 200
    assert b"Tulsa Python" in response.content
    assert b"Monthly Python talks" in response.content
    assert b"CFP Closed" in response.content
    assert b"#123456" in response.content


def test_meetup_brand_override_does_not_create_organization(client: Client) -> None:
    MeetupFactory.create(name="Dallas Python", slug="dallas", primary_color="#765432")
    response = client.get("/meetups/dallas/")
    assert response.status_code == 200
    assert b"#765432" in response.content
    assert b"CFP Open" in response.content
    assert not Organization.objects.exists()


def test_inactive_and_missing_meetups_are_hidden(client: Client) -> None:
    MeetupFactory.create(slug="inactive", is_active=False)
    assert client.get("/meetups/inactive/").status_code == 404
    assert client.get("/meetups/missing/").status_code == 404


def test_event_page_shows_scoped_event_and_cfp_dates(client: Client) -> None:
    meetup = MeetupFactory.create(slug="tulsa")
    now = timezone.now()
    event = EventFactory.create(
        meetup=meetup,
        name="Python Day",
        slug="python-day",
        description="An event for Python speakers",
        cfp_open_date=now - timedelta(days=2),
        cfp_close_date=now - timedelta(days=1),
    )
    response = client.get("/meetups/tulsa/events/python-day/")
    assert response.status_code == 200
    assert b"Python Day" in response.content
    assert b"An event for Python speakers" in response.content
    assert b"CFP Closed" in response.content
    assert event.date.isoformat().encode() in response.content
    assert client.get("/meetups/another/events/python-day/").status_code == 404


def test_archived_event_returns_404_with_archived_message(client: Client) -> None:
    meetup = MeetupFactory.create(slug="tulsa")
    EventFactory.create(meetup=meetup, slug="python-day", is_archived=True)
    response = client.get("/meetups/tulsa/events/python-day/")
    assert response.status_code == 404
    assert b"This event is archived" in response.content


def test_event_of_inactive_meetup_is_hidden(client: Client) -> None:
    meetup = MeetupFactory.create(slug="tulsa", is_active=False)
    EventFactory.create(meetup=meetup, slug="python-day")
    assert client.get("/meetups/tulsa/events/python-day/").status_code == 404
