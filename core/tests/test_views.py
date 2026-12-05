# ABOUTME: Tests what the public CFP landing page displays.
# ABOUTME: Verifies that inactive meetups stay hidden.

import pytest
from django.test import Client

from tests.factories import MeetupFactory, OrganizationFactory


@pytest.mark.django_db
def test_landing_shows_organization_and_active_meetups(client: Client) -> None:
    OrganizationFactory.create(name="Python Community")
    MeetupFactory.create(name="Tulsa Python", slug="tulsa")
    MeetupFactory.create(name="Inactive Python", slug="inactive", is_active=False)
    MeetupFactory.create(name="Closed Python", slug="closed", cfp_mode="time_boxed")

    response = client.get("/")
    assert response.status_code == 200
    assert b"Python Community" in response.content
    assert b"CFP Open" in response.content
    assert b"CFP Closed" in response.content
    assert b'href="/meetups/tulsa/"' in response.content
    assert b'href="/submit/"' in response.content
    assert b"Inactive Python" not in response.content
