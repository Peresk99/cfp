# ABOUTME: Renders the role-scoped organizer dashboard and meetup shell.
# ABOUTME: Enforces dashboard access consistently with the shared meetup policy.

from typing import Any

from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.http import HttpRequest, HttpResponse, HttpResponseBadRequest
from django.utils.decorators import method_decorator
from django.utils.functional import cached_property
from django.views import View
from django.views.decorators.cache import never_cache
from django.views.decorators.vary import vary_on_headers
from django.views.generic import TemplateView

from meetups.models import Meetup
from submissions.models import SubmissionStatus
from users.mixins import MeetupRoleRequiredMixin
from users.models import CustomUser, MeetupRole
from users.permissions import can_export, can_manage_submissions, get_user_role, is_super_admin

from .bulk_actions import bulk_change_status
from .export import generate_csv, generate_json
from .filters import SORT_CHOICES, filter_submissions, parse_filter_date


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


@method_decorator(never_cache, name="dispatch")
@method_decorator(vary_on_headers("HX-Request"), name="dispatch")
class MeetupDashboardView(MeetupRoleRequiredMixin, TemplateView):
    required_role = MeetupRole.Role.READ
    template_name = "dashboard/meetup_dashboard.html"

    @cached_property
    def dashboard_meetup(self) -> Meetup:
        return super().get_meetup()

    def get_meetup(self) -> Meetup:
        return self.dashboard_meetup

    def get_template_names(self) -> list[str]:
        if self.request.headers.get("HX-Request") == "true":
            return ["dashboard/partials/submissions_table.html"]
        return super().get_template_names()

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        meetup = self.get_meetup()
        role = get_user_role(self.request.user, meetup)
        labels = {**dict(MeetupRole.Role.choices), "superadmin": "Super-Admin"}
        params = self.request.GET
        paginator = Paginator(filter_submissions(meetup, params), 25)
        return {
            **context,
            "meetup": meetup,
            "role_label": labels.get(role or "", ""),
            "status_choices": SubmissionStatus.choices,
            "bulk_status_choices": [
                (value, label) for value, label in SubmissionStatus.choices if value != SubmissionStatus.SUBMITTED
            ],
            "sort_choices": SORT_CHOICES.items(),
            "page_obj": paginator.get_page(params.get("page")),
            "can_manage_submissions": can_manage_submissions(self.request.user, meetup),
            "can_export": can_export(self.request.user, meetup),
        }


class BulkActionView(MeetupDashboardView):
    required_role = MeetupRole.Role.WRITE
    http_method_names = ("post", "options")

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        user = request.user
        if not isinstance(user, CustomUser):
            raise PermissionDenied

        raw_ids = request.POST.getlist("target_ids")
        new_status = request.POST.get("new_status", "")
        scheduled_date = None
        if new_status == SubmissionStatus.SCHEDULED:
            scheduled_date = parse_filter_date(request.POST.get("scheduled_date", ""))

        error = ""
        if not raw_ids:
            error = "Select at least one submission."
        elif len(raw_ids) > 25 or any(
            not value.isascii() or not value.isdecimal() or len(value) > 19 or not 0 < int(value) <= 2**63 - 1
            for value in raw_ids
        ):
            error = "Select up to 25 valid submissions."
        elif new_status not in SubmissionStatus.values or new_status == SubmissionStatus.SUBMITTED:
            error = "Choose a valid status."
        elif new_status == SubmissionStatus.SCHEDULED and scheduled_date is None:
            error = "Enter a valid scheduled date."

        extra: dict[str, Any] = {"bulk_error": error}
        if not error:
            extra["bulk_result"] = bulk_change_status(
                (int(value) for value in raw_ids),
                new_status,
                user,
                meetup=self.get_meetup(),
                scheduled_date=scheduled_date,
            )
        code = 400 if error and request.headers.get("HX-Request") != "true" else 200
        return self.render_to_response(self.get_context_data(**extra), status=code)


@method_decorator(never_cache, name="dispatch")
class ExportView(MeetupRoleRequiredMixin, View):
    required_role = MeetupRole.Role.WRITE

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        format_name = request.GET.get("format", "csv")
        if format_name not in ("csv", "json"):
            return HttpResponseBadRequest("Choose CSV or JSON.")
        meetup = self.get_meetup()
        queryset = filter_submissions(meetup, request.GET)
        generator = generate_csv if format_name == "csv" else generate_json
        return generator(meetup, queryset)
