# ABOUTME: Protects class-based dashboard views with meetup role checks.
# ABOUTME: Applies the required role to the meetup identified by the route.

from typing import Any

from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.http import HttpRequest, HttpResponseBase
from django.shortcuts import get_object_or_404

from meetups.models import Meetup

from .permissions import has_meetup_role


class MeetupRoleRequiredMixin(LoginRequiredMixin):
    required_role: str
    kwargs: dict[str, Any]
    login_url = "admin:login"

    def get_meetup(self) -> Meetup:
        return get_object_or_404(Meetup, slug=self.kwargs["slug"])

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponseBase:
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not has_meetup_role(request.user, self.get_meetup(), self.required_role):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)
