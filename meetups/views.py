# ABOUTME: Displays public CFP information for meetups and events.
# ABOUTME: Hides inactive meetups and returns an archive notice for archived events.

from django.core.exceptions import ValidationError
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_safe

from core.models import hex_color
from submissions.form_assembly import get_dynamic_fields, get_event_fields
from submissions.forms import dynamic_form_context, global_fields_form

from .models import Event, Meetup


def branding_colors(meetup: Meetup) -> dict[str, str]:
    colors = {"primary_color": meetup.effective_primary_color, "secondary_color": meetup.effective_secondary_color}
    for key, color in colors.items():
        try:
            hex_color(color)
        except ValidationError:
            colors[key] = "#000000" if key == "primary_color" else "#ffffff"
    return colors


@require_safe
def meetup_detail(request: HttpRequest, slug: str) -> HttpResponse:
    meetup = get_object_or_404(Meetup, slug=slug, is_active=True)
    context = {"meetup": meetup, "is_open": meetup.cfp_is_open, **branding_colors(meetup)}
    if context["is_open"]:
        context.update(global_form=global_fields_form(), **dynamic_form_context(get_dynamic_fields([meetup.pk])))
    return render(request, "meetups/detail.html", context)


@require_safe
def event_detail(request: HttpRequest, meetup_slug: str, event_slug: str) -> HttpResponse:
    event = get_object_or_404(
        Event.objects.select_related("meetup"), slug=event_slug, meetup__slug=meetup_slug, meetup__is_active=True
    )
    if event.is_archived:
        return render(request, "meetups/archived.html", status=404)
    context = {"event": event, "meetup": event.meetup, "is_open": event.cfp_is_open, **branding_colors(event.meetup)}
    if context["is_open"]:
        context.update(global_form=global_fields_form(), **dynamic_form_context(get_event_fields(event)))
    return render(request, "meetups/event_detail.html", context)
