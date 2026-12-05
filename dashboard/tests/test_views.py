# ABOUTME: Tests organizer sign-in and meetup dashboard access.
# ABOUTME: Checks that the dashboard exposes only authorized meetups.

import pytest
from django.test import Client

from tests.factories import MeetupFactory, MeetupRoleFactory, SuperAdminFactory, UserFactory
from users.models import CustomUser

pytestmark = pytest.mark.django_db


def test_anonymous_redirects_to_account_login(client: Client) -> None:
    response = client.get("/dashboard/")
    assert response.status_code == 302
    assert response.headers["Location"] == "/accounts/login/?next=/dashboard/"


def test_dashboard_lists_only_authorized_meetups(client: Client) -> None:
    assignment = MeetupRoleFactory.create(meetup__name="Visible Python", meetup__slug="visible")
    MeetupFactory.create(name="Unassigned Python", slug="unassigned")
    client.force_login(assignment.user)

    response = client.get("/dashboard/")
    assert response.status_code == 200
    assert b"Visible Python" in response.content
    assert b"Unassigned Python" not in response.content
    assert client.get("/dashboard/meetups/visible/").status_code == 200
    assert client.get("/dashboard/meetups/unassigned/").status_code == 403


def test_dashboard_requires_a_role_or_global_access(client: Client) -> None:
    client.force_login(UserFactory.create())
    assert client.get("/dashboard/").status_code == 403

    MeetupFactory.create(slug="visible")
    client.force_login(SuperAdminFactory.create())
    assert client.get("/dashboard/").status_code == 200
    assert client.get("/dashboard/meetups/visible/").status_code == 200


def test_email_sign_in_and_post_logout(client: Client) -> None:
    assignment = MeetupRoleFactory.create()
    user = assignment.user
    user.set_password("test-dashboard-password")
    user.save()

    response = client.post("/accounts/login/", {"login": user.email, "password": "test-dashboard-password"})
    assert response.status_code == 302
    assert response.headers["Location"] == "/dashboard/"
    assert client.get("/dashboard/").status_code == 200
    assert client.get("/accounts/logout/").status_code == 200
    assert client.get("/dashboard/").status_code == 200
    assert client.post("/accounts/logout/").status_code == 302
    assert client.get("/dashboard/").status_code == 302


def test_signup_creates_an_account_without_dashboard_access(client: Client) -> None:
    assert client.get("/accounts/signup/").status_code == 200
    response = client.post(
        "/accounts/signup/",
        {
            "email": "new-organizer@example.com",
            "password1": "test-dashboard-password",
            "password2": "test-dashboard-password",
        },
    )
    assert response.status_code == 302
    assert CustomUser.objects.get(email="new-organizer@example.com").username
    assert client.get("/dashboard/").status_code == 403
