# ABOUTME: Renders proposal forms and processes validated submissions.
# ABOUTME: Keeps dynamic questions scoped to eligible meetups and events.

from re import fullmatch
from typing import Any
from uuid import UUID

from django.conf import settings
from django.core.exceptions import ValidationError
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from meetups.models import Event, Meetup

from .captcha import verify_captcha
from .form_assembly import get_dynamic_fields, get_event_fields, get_open_meetups
from .forms import dynamic_form_context, global_fields_form
from .models import Submission
from .services import create_submission


def selected_meetup_ids(request: HttpRequest) -> set[int]:
    return {
        int(value)
        for value in request.POST.getlist("meetup_ids")
        if fullmatch(r"[0-9]{1,19}", value) and int(value) <= 2**63 - 1
    }


def proposal_context(request: HttpRequest, meetups: list[Meetup], event: Event | None = None) -> dict[str, Any]:
    data, files = (request.POST, request.FILES) if request.method == "POST" else (None, None)
    fields = get_event_fields(event) if event else get_dynamic_fields(meetup.pk for meetup in meetups)
    return {
        "global_form": global_fields_form(data, files),
        **dynamic_form_context(fields, data, files),
        "captcha_site_key": settings.CAPTCHA_SITE_KEY,
    }


def save_proposal(
    request: HttpRequest, context: dict[str, Any], meetup_ids: set[int], event: Event | None = None
) -> HttpResponse | None:
    forms = [context["global_form"], context["optional_form"], *(form for _, form in context["question_forms"])]
    valid = [form.is_valid() for form in forms]
    if not meetup_ids:
        context["submission_errors"] = ["Choose at least one meetup."]
    if not all(valid) or not meetup_ids:
        return None

    try:
        verify_captcha(request.POST.get("cf-turnstile-response", ""))
        form_data = {key: value for form in forms for key, value in form.cleaned_data.items()}
        proposal = create_submission(form_data, meetup_ids, event_id=event.pk if event else None)
    except ValidationError as error:
        context["submission_errors"] = error.messages
        return None

    return redirect("submission-confirmation", token=proposal.withdrawal_token)


@require_http_methods(["GET", "HEAD", "POST"])
def multi_submit(request: HttpRequest) -> HttpResponse:
    meetup_ids = selected_meetup_ids(request)
    available = get_open_meetups()
    selected = [meetup for meetup in available if meetup.pk in meetup_ids]
    context = {
        "meetups": available,
        "selected_ids": meetup_ids,
        **proposal_context(request, selected),
    }
    if request.method == "POST":
        response = save_proposal(request, context, meetup_ids)
        if response is not None:
            return response
        return render(request, "submissions/multi_submit.html", context, status=400)
    return render(request, "submissions/multi_submit.html", context)


@require_POST
def dynamic_fields_view(request: HttpRequest) -> HttpResponse:
    meetups = get_open_meetups(selected_meetup_ids(request))
    fields = get_dynamic_fields(meetup.pk for meetup in meetups)
    return render(request, "submissions/partials/dynamic_fields.html", {**dynamic_form_context(fields)})


@require_safe
def confirmation(request: HttpRequest, token: UUID) -> HttpResponse:
    proposal = get_object_or_404(Submission, withdrawal_token=token)
    response = render(request, "submissions/confirmation.html", {"proposal": proposal})
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response
