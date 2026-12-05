# ABOUTME: Displays public CFP information for meetups and events.
# ABOUTME: Hides inactive meetups and returns an archive notice for archived events.

from django.core.exceptions import ValidationError
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_http_methods

from core.models import hex_color
from submissions.views import proposal_context, save_proposal

from .models import Event, Meetup


def branding_colors(meetup: Meetup) -> dict[str, str]:
    colors = {"primary_color": meetup.effective_primary_color, "secondary_color": meetup.effective_secondary_color}
    for key, color in colors.items():
        try:
            hex_color(color)
        except ValidationError:
            colors[key] = "#000000" if key == "primary_color" else "#ffffff"
    return colors


@require_http_methods(["GET", "HEAD", "POST"])
def meetup_detail(request: HttpRequest, slug: str) -> HttpResponse:
    meetup = get_object_or_404(Meetup, slug=slug, is_active=True)
    context = {"meetup": meetup, "is_open": meetup.cfp_is_open, **branding_colors(meetup)}
    if context["is_open"]:
        context.update(proposal_context(request, [meetup]))
        if request.method == "POST":
            response = save_proposal(request, context, {meetup.pk})
            if response is not None:
                return response
    return render(request, "meetups/detail.html", context, status=400 if request.method == "POST" else 200)


@require_http_methods(["GET", "HEAD", "POST"])
def event_detail(request: HttpRequest, meetup_slug: str, event_slug: str) -> HttpResponse:
    event = get_object_or_404(
        Event.objects.select_related("meetup"), slug=event_slug, meetup__slug=meetup_slug, meetup__is_active=True
    )
    if event.is_archived:
        return render(request, "meetups/archived.html", status=404)
    context = {"event": event, "meetup": event.meetup, "is_open": event.cfp_is_open, **branding_colors(event.meetup)}
    if context["is_open"]:
        context.update(proposal_context(request, [event.meetup], event))
        if request.method == "POST":
            response = save_proposal(request, context, {event.meetup_id}, event)
            if response is not None:
                return response
    return render(request, "meetups/event_detail.html", context, status=400 if request.method == "POST" else 200)
