# ABOUTME: Tests dynamic proposal field selection and grouping.
# ABOUTME: Covers shared fields, hidden questions, and open CFP eligibility.

import pytest
from django.test import Client

from meetups.models import MeetupOptionalFieldConfig
from submissions.form_assembly import get_dynamic_fields
from tests.factories import (
    CustomQuestionFactory,
    EventFactory,
    GlobalFormFieldFactory,
    MeetupFactory,
    StandardOptionalFieldFactory,
)

pytestmark = pytest.mark.django_db


def test_selected_meetups_share_optional_fields_but_keep_their_own_questions() -> None:
    first = MeetupFactory.create()
    second = MeetupFactory.create()
    shared = StandardOptionalFieldFactory.create()
    for meetup in (first, second):
        MeetupOptionalFieldConfig.objects.create(meetup=meetup, standard_field=shared)

    first_question = CustomQuestionFactory.create(meetup=first)
    second_question = CustomQuestionFactory.create(meetup=second)
    CustomQuestionFactory.create(meetup=first, is_active=False)
    CustomQuestionFactory.create(event=EventFactory.create(meetup=first))

    fields = get_dynamic_fields([first.pk, second.pk])
    assert fields["optional_fields"] == [shared]
    assert fields["custom_questions"] == {first.pk: [first_question], second.pk: [second_question]}
    assert get_dynamic_fields([]) == {"optional_fields": [], "custom_questions": {}}


def test_dynamic_endpoint_returns_only_questions_for_open_meetups(client: Client) -> None:
    opened = MeetupFactory.create(name="Tulsa Python")
    closed = MeetupFactory.create(cfp_mode="time_boxed")
    question = CustomQuestionFactory.create(
        meetup=opened, label="Audience", field_type="single_select", options=["All levels"]
    )
    CustomQuestionFactory.create(meetup=closed, label="Hidden question")
    response = client.post("/submit/dynamic-fields/", {"meetup_ids": [opened.pk, closed.pk]})

    assert response.status_code == 200
    assert b"Tulsa Python" in response.content
    assert b"All levels" in response.content
    assert f'name="custom_{question.pk}"'.encode() in response.content
    assert b"Hidden question" not in response.content
    assert b"<!doctype" not in response.content.lower()
    assert client.post("/submit/dynamic-fields/").content.strip() == b""
    assert client.get("/submit/dynamic-fields/").status_code == 405


def test_public_forms_show_matching_fields(client: Client) -> None:
    GlobalFormFieldFactory.create(label="Email", is_required=True)
    meetup = MeetupFactory.create(slug="tulsa", name="Tulsa Python")
    MeetupFactory.create(name="Closed Python", cfp_mode="time_boxed")
    event = EventFactory.create(meetup=meetup, slug="python-day")
    CustomQuestionFactory.create(meetup=meetup, label="Meetup audience")
    CustomQuestionFactory.create(event=event, label="Event track")

    multi_response = client.get("/submit/")
    assert b'type="email"' in multi_response.content
    assert b"Tulsa Python" in multi_response.content
    assert b"Closed Python" not in multi_response.content
    assert b'hx-post="/submit/dynamic-fields/"' in multi_response.content
    assert b'hx-params="meetup_ids"' in multi_response.content

    meetup_response = client.get("/meetups/tulsa/")
    assert b"Meetup audience" in meetup_response.content
    assert b"Event track" not in meetup_response.content

    event_response = client.get("/meetups/tulsa/events/python-day/")
    assert b"Event track" in event_response.content
    assert b"Meetup audience" not in event_response.content


def test_dynamic_endpoint_requires_csrf_and_accepts_token_from_form() -> None:
    meetup = MeetupFactory.create()
    client = Client(enforce_csrf_checks=True)
    assert client.post("/submit/dynamic-fields/", {"meetup_ids": meetup.pk}).status_code == 403
    assert client.get("/submit/").status_code == 200
    assert (
        client.post(
            "/submit/dynamic-fields/",
            {"meetup_ids": [meetup.pk, "invalid", "9999999999999999999"]},
            headers={"X-CSRFToken": client.cookies["csrftoken"].value},
        ).status_code
        == 200
    )
