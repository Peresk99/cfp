# ABOUTME: Renders the multi-meetup proposal form and HTMX field fragments.
# ABOUTME: Limits dynamic fields to selected meetups with an open CFP.

from re import fullmatch

from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.views.decorators.http import require_POST, require_safe

from .form_assembly import get_dynamic_fields, get_open_meetups
from .forms import dynamic_form_context, global_fields_form


@require_safe
def multi_submit(request: HttpRequest) -> HttpResponse:
    return render(
        request, "submissions/multi_submit.html", {"meetups": get_open_meetups(), "global_form": global_fields_form()}
    )


@require_POST
def dynamic_fields_view(request: HttpRequest) -> HttpResponse:
    selected_ids = {
        int(value)
        for value in request.POST.getlist("meetup_ids")
        if fullmatch(r"[0-9]{1,19}", value) and int(value) <= 2**63 - 1
    }
    meetups = get_open_meetups(selected_ids)
    fields = get_dynamic_fields(meetup.pk for meetup in meetups)
    return render(request, "submissions/partials/dynamic_fields.html", {**dynamic_form_context(fields)})
