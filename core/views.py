# ABOUTME: Builds the public organization landing page.
# ABOUTME: Lists the active meetups and their current CFP availability.

from django.http import HttpRequest, HttpResponse
from django.shortcuts import render

from meetups.models import Meetup

from .models import Organization


def landing(request: HttpRequest) -> HttpResponse:
    return render(
        request,
        "core/landing.html",
        {
            "organization": Organization.objects.first() or Organization(name="PyTexas"),
            "meetups": Meetup.objects.filter(is_active=True),
        },
    )
