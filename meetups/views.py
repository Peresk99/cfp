# ABOUTME: Displays public CFP information for meetups and events.
# ABOUTME: Hides inactive meetups and returns an archive notice for archived events.

from django.core.exceptions import ValidationError
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, render

from core.models import hex_color

from .models import Event, Meetup


def branding_colors(meetup: Meetup) -> dict[str, str]:
    colors = {"primary_color": meetup.effective_primary_color, "secondary_color": meetup.effective_secondary_color}
    for key, color in colors.items():
        try:
            hex_color(color)
        except ValidationError:
            colors[key] = "#000000" if key == "primary_color" else "#ffffff"
    return colors


def meetup_detail(request: HttpRequest, slug: str) -> HttpResponse:
    meetup = get_object_or_404(Meetup, slug=slug, is_active=True)
    return render(request, "meetups/detail.html", {"meetup": meetup, **branding_colors(meetup)})


def event_detail(request: HttpRequest, meetup_slug: str, event_slug: str) -> HttpResponse:
    event = get_object_or_404(
        Event.objects.select_related("meetup"), slug=event_slug, meetup__slug=meetup_slug, meetup__is_active=True
    )
    if event.is_archived:
        return render(request, "meetups/archived.html", status=404)
    return render(
        request, "meetups/event_detail.html", {"event": event, "meetup": event.meetup, **branding_colors(event.meetup)}
    )
