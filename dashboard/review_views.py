# ABOUTME: Displays and updates a proposal within one meetup dashboard.
# ABOUTME: Enforces role checks on votes, notes, status changes, and downloads.

from typing import Any

from django import forms
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Q, QuerySet
from django.http import FileResponse, Http404, HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.decorators import method_decorator
from django.utils.functional import cached_property
from django.views import View
from django.views.decorators.cache import never_cache

from reviews.models import Note, Review, StatusChange, Vote, vote_summary
from reviews.transitions import VALID_TRANSITIONS, transition_status
from submissions.models import FileUpload, SubmissionFieldResponse, SubmissionMeetup, SubmissionStatus
from users.mixins import MeetupRoleRequiredMixin
from users.models import CustomUser, MeetupRole
from users.permissions import can_manage_submissions, can_vote

Role = MeetupRole.Role


@method_decorator(never_cache, name="dispatch")
class SubmissionTargetView(MeetupRoleRequiredMixin, View):
    required_role = Role.READ

    @cached_property
    def target(self) -> SubmissionMeetup:
        return get_object_or_404(
            SubmissionMeetup.objects.select_related("submission", "meetup", "event"),
            pk=self.kwargs["target_id"],
            meetup=self.get_meetup(),
        )

    def visible_answers(self) -> QuerySet[SubmissionFieldResponse]:
        target = self.target
        return (
            SubmissionFieldResponse.objects.filter(submission=target.submission)
            .filter(
                Q(custom_question__isnull=True)
                | Q(custom_question__meetup=target.meetup, custom_question__event=target.event)
            )
            .select_related("global_field", "standard_field", "custom_question")
            .order_by("pk")
        )

    def review_context(self) -> dict[str, Any]:
        request_user = self.request.user
        target = self.target
        can_review = can_vote(request_user, target.meetup)
        can_manage = can_manage_submissions(request_user, target.meetup)
        next_statuses = VALID_TRANSITIONS.get(target.status, ())
        return {
            "target": target,
            "votes": Review.objects.filter(submission_meetup=target)
            .select_related("reviewer")
            .order_by("created_at", "pk"),
            "vote_counts": vote_summary(target),
            "notes": Note.objects.filter(submission_meetup=target).select_related("author"),
            "history": StatusChange.objects.filter(submission_meetup=target).select_related("changed_by"),
            "status_options": [(value, SubmissionStatus(value).label) for value in next_statuses],
            "can_mark_email_sent": SubmissionStatus.EMAIL_SENT in next_statuses,
            "can_review": can_review,
            "can_manage": can_manage,
        }

    def detail_response(self, request: HttpRequest, *, error: str = "") -> HttpResponse:
        target = self.target
        context = self.review_context()
        if context["can_manage"]:
            context["other_targets"] = (
                SubmissionMeetup.objects.filter(submission=target.submission)
                .exclude(pk=target.pk)
                .select_related("meetup", "event")
                .order_by("meetup__name", "event__name", "pk")
            )
        context.update(
            answers=self.visible_answers().exclude(
                global_field__label__in=[
                    "Name",
                    "Email",
                    "Talk Title",
                    "Abstract",
                    "Description",
                    "Speaker Bio",
                ]
            ),
            action_error=error,
        )
        return render(request, "dashboard/submission_detail.html", context, status=400 if error else 200)


class SubmissionDetailView(SubmissionTargetView):
    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        return self.detail_response(request)


class ReviewActionView(SubmissionTargetView):
    fragment: str

    def result(self, request: HttpRequest, *, error: str = "") -> HttpResponse:
        if request.headers.get("HX-Request") == "true":
            return render(request, self.fragment, {**self.review_context(), "action_error": error})
        if error:
            return self.detail_response(request, error=error)
        return redirect("dashboard:submission-detail", slug=self.target.meetup.slug, target_id=self.target.pk)

    def actor(self) -> CustomUser:
        user = self.request.user
        if not isinstance(user, CustomUser):
            raise PermissionDenied
        return user


class VoteView(ReviewActionView):
    required_role = Role.REVIEWER
    fragment = "dashboard/partials/review_votes.html"

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        target = self.target
        vote = request.POST.get("vote")
        if vote not in Vote.values:
            return self.result(request, error="Choose thumbs up or thumbs down.")
        Review.objects.update_or_create(submission_meetup=target, reviewer=self.actor(), defaults={"vote": vote})
        return self.result(request)


class AddNoteView(ReviewActionView):
    required_role = Role.REVIEWER
    fragment = "dashboard/partials/review_notes.html"

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        target = self.target
        body = request.POST.get("body", "").strip()
        if not body or len(body) > 4000:
            return self.result(request, error="Enter a note between 1 and 4,000 characters.")
        Note.objects.create(submission_meetup=target, author=self.actor(), body=body)
        return self.result(request)


class ChangeStatusView(ReviewActionView):
    required_role = Role.WRITE
    fragment = "dashboard/partials/review_status.html"

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        target = self.target
        status = request.POST.get("new_status", "")
        try:
            scheduled_date = None
            if status == SubmissionStatus.SCHEDULED:
                scheduled_date = forms.DateField(required=False, input_formats=["%Y-%m-%d"]).clean(
                    request.POST.get("scheduled_date")
                )
            transition_status(target, status, self.actor(), scheduled_date)
        except ValidationError:
            return self.result(request, error="Enter a valid scheduled date.")
        except ValueError as error:
            target.refresh_from_db()
            return self.result(request, error=str(error))
        return self.result(request)


class AttachmentView(SubmissionTargetView):
    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> FileResponse:
        answer = get_object_or_404(self.visible_answers(), pk=self.kwargs["response_id"])
        file_name = answer.value_file.name
        if not file_name:
            raise Http404
        original_name = (
            FileUpload.objects.filter(submission=answer.submission, field_response=answer, file=file_name)
            .values_list("original_filename", flat=True)
            .first()
        )
        try:
            attachment = answer.value_file.open("rb")
        except FileNotFoundError as error:
            raise Http404 from error
        response = FileResponse(
            attachment,
            as_attachment=True,
            filename=original_name or file_name.rsplit("/", 1)[-1],
            content_type="application/octet-stream",
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response
