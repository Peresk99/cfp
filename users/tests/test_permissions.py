# ABOUTME: Tests meetup role inheritance and isolation.
# ABOUTME: Checks that the dashboard permission mixin denies unauthorized requests.

import pytest
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.test import RequestFactory
from django.views import View

from meetups.models import Meetup
from users.mixins import MeetupRoleRequiredMixin
from users.models import CustomUser, MeetupRole
from users.permissions import get_user_role, has_meetup_role

pytestmark = pytest.mark.django_db


class ProtectedView(MeetupRoleRequiredMixin, View):
    required_role = "reviewer"

    def get(self, request, **kwargs):
        return HttpResponse("OK")


def test_role_hierarchy_and_meetup_scope() -> None:
    user = CustomUser.objects.create_user(username="reviewer")
    meetup = Meetup.objects.create(name="Tulsa Python", slug="tulsa")
    other = Meetup.objects.create(name="Dallas Python", slug="dallas")
    MeetupRole.objects.create(user=user, meetup=meetup, role="write")

    assert get_user_role(user, meetup) == "write"
    assert has_meetup_role(user, meetup, "reviewer")
    assert not has_meetup_role(user, meetup, "admin")
    assert get_user_role(user, other) is None
    assert not has_meetup_role(user, other, "read")


def test_superadmin_and_anonymous() -> None:
    meetup = Meetup.objects.create(name="Tulsa Python", slug="tulsa")
    user = CustomUser.objects.create_user(username="admin", is_superadmin=True)

    assert get_user_role(user, meetup) == "superadmin"
    assert has_meetup_role(user, meetup, "admin")
    assert not has_meetup_role(AnonymousUser(), meetup, "read")


def test_permission_mixin_checks_access_before_serving_view() -> None:
    meetup = Meetup.objects.create(name="Tulsa Python", slug="tulsa")
    user = CustomUser.objects.create_user(username="reviewer")
    request = RequestFactory().get("/dashboard/meetups/tulsa/")
    view = ProtectedView.as_view()

    request.user = AnonymousUser()
    assert view(request, slug=meetup.slug).status_code == 302
    request.user = user
    with pytest.raises(PermissionDenied):
        view(request, slug=meetup.slug)
    MeetupRole.objects.create(user=user, meetup=meetup, role="reviewer")
    assert view(request, slug=meetup.slug).status_code == 200
