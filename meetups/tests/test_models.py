# ABOUTME: Tests meetup and event CFP windows and inherited branding.
# ABOUTME: Checks that optional field settings remain scoped to a meetup.

from datetime import timedelta

import pytest
from django.utils import timezone

from core.models import Organization, StandardOptionalField
from meetups.models import Event, Meetup, MeetupOptionalFieldConfig

pytestmark = pytest.mark.django_db


def test_meetup_window_and_branding() -> None:
    organization = Organization.get_instance()
    meetup = Meetup(name="Tulsa Python", slug="tulsa")
    assert meetup.cfp_is_open
    assert meetup.effective_primary_color == organization.primary_color
    meetup.primary_color = "#123456"
    assert meetup.effective_primary_color == "#123456"

    meetup.cfp_mode = "time_boxed"
    assert not meetup.cfp_is_open
    now = timezone.now()
    meetup.cfp_open_date = now - timedelta(days=1)
    meetup.cfp_close_date = now + timedelta(days=1)
    assert meetup.cfp_is_open
    meetup.is_active = False
    assert not meetup.cfp_is_open


def test_event_closes_when_archived_or_parent_is_deactivated() -> None:
    meetup = Meetup(name="Tulsa Python", slug="tulsa")
    now = timezone.now()
    event = Event(
        meetup=meetup,
        cfp_open_date=now - timedelta(days=1),
        cfp_close_date=now + timedelta(days=1),
    )
    assert event.cfp_is_open
    event.is_archived = True
    assert not event.cfp_is_open
    event.is_archived = False
    meetup.is_active = False
    assert not event.cfp_is_open


def test_enabled_optional_fields_are_scoped_to_meetup() -> None:
    meetup = Meetup.objects.create(name="Tulsa Python", slug="tulsa")
    another = Meetup.objects.create(name="Dallas Python", slug="dallas")
    enabled = StandardOptionalField.objects.create(label="Talk Length", field_type="single_select")
    disabled = StandardOptionalField.objects.create(label="Speaker Links", field_type="short_text")
    MeetupOptionalFieldConfig.objects.create(meetup=meetup, standard_field=enabled)
    MeetupOptionalFieldConfig.objects.create(meetup=meetup, standard_field=disabled, is_enabled=False)
    MeetupOptionalFieldConfig.objects.create(meetup=another, standard_field=disabled)

    assert list(MeetupOptionalFieldConfig.get_enabled_fields(meetup)) == [enabled]
