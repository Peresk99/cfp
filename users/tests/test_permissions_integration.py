# ABOUTME: Exercises dashboard permissions across all meetup roles.
# ABOUTME: Checks role management limits and keeps access scoped to each meetup.

import pytest
from django.contrib.auth.models import AnonymousUser

from tests.factories import MeetupFactory, MeetupRoleFactory, SuperAdminFactory, UserFactory
from users.permissions import (
    can_add_notes,
    can_export,
    can_manage_events,
    can_manage_meetup_settings,
    can_manage_roles,
    can_manage_submissions,
    can_view_submissions,
    can_vote,
    is_super_admin,
)

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize(
    ("role", "review", "write", "admin"),
    [
        ("read", False, False, False),
        ("reviewer", True, False, False),
        ("write", True, True, False),
        ("admin", True, True, True),
    ],
)
def test_role_capabilities(role: str, review: bool, write: bool, admin: bool) -> None:
    assignment = MeetupRoleFactory.create(role=role)
    user, meetup = assignment.user, assignment.meetup

    assert can_view_submissions(user, meetup)
    assert can_vote(user, meetup) is review
    assert can_add_notes(user, meetup) is review
    assert can_manage_submissions(user, meetup) is write
    assert can_export(user, meetup) is write
    assert can_manage_meetup_settings(user, meetup) is admin
    assert can_manage_events(user, meetup) is admin
    assert can_manage_roles(user, meetup, "reviewer") is write
    assert can_manage_roles(user, meetup, "read") is admin
    assert can_manage_roles(user, meetup, "write") is admin
    assert not can_manage_roles(user, meetup, "admin")


def test_meetup_roles_are_independent() -> None:
    assignment = MeetupRoleFactory.create(role="admin")
    user = assignment.user
    second = MeetupRoleFactory.create(user=user, role="read").meetup
    unassigned = MeetupFactory.create()

    assert can_manage_meetup_settings(user, assignment.meetup)
    assert can_view_submissions(user, second)
    assert not can_vote(user, second)
    assert not can_view_submissions(user, unassigned)


def test_global_access_requires_active_cfp_superadmin() -> None:
    meetup = MeetupFactory.create()
    superadmin = SuperAdminFactory.create()
    django_superuser = UserFactory.create(is_superuser=True)

    assert is_super_admin(superadmin)
    assert can_manage_roles(superadmin, meetup, "admin")
    assert can_manage_events(superadmin, meetup)
    assert not can_manage_roles(superadmin, meetup, "superadmin")
    assert not can_view_submissions(django_superuser, meetup)
    assert not can_view_submissions(AnonymousUser(), meetup)

    superadmin.is_active = False
    assert not is_super_admin(superadmin)
    assert not can_view_submissions(superadmin, meetup)
