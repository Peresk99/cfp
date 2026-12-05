# ABOUTME: Renders the role-scoped organizer dashboard and meetup shell.
# ABOUTME: Enforces dashboard access consistently with the shared meetup policy.

from typing import Any

from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.utils.functional import cached_property
from django.views.generic import TemplateView

from meetups.models import Meetup
from users.mixins import MeetupRoleRequiredMixin
from users.models import CustomUser, MeetupRole
from users.permissions import get_user_role, is_super_admin


class DashboardHomeView(LoginRequiredMixin, TemplateView):
    template_name = "dashboard/home.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        user = self.request.user
        if not isinstance(user, CustomUser) or not user.is_active:
            raise PermissionDenied

        if is_super_admin(user):
            context["entries"] = [(meetup, "Super-Admin") for meetup in Meetup.objects.all()]
        else:
            assignments = (
                MeetupRole.objects.filter(user=user, role__in=MeetupRole.Role.values)
                .select_related("meetup")
                .order_by("meetup__name", "meetup_id")
            )
            if not assignments:
                raise PermissionDenied
            labels = dict(MeetupRole.Role.choices)
            context["entries"] = [(assignment.meetup, labels[assignment.role]) for assignment in assignments]
        return context


class MeetupDashboardView(MeetupRoleRequiredMixin, TemplateView):
    required_role = MeetupRole.Role.READ
    template_name = "dashboard/meetup_dashboard.html"

    @cached_property
    def dashboard_meetup(self) -> Meetup:
        return super().get_meetup()

    def get_meetup(self) -> Meetup:
        return self.dashboard_meetup

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        meetup = self.get_meetup()
        role = get_user_role(self.request.user, meetup)
        labels = {**dict(MeetupRole.Role.choices), "superadmin": "Super-Admin"}
        return {**context, "meetup": meetup, "role_label": labels.get(role or "", "")}
