# ABOUTME: Tests the scope of custom proposal questions.
# ABOUTME: Rejects an event that belongs to a different meetup.

from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from meetups.models import Event, Meetup
from submissions.models import CustomQuestion


def test_event_must_belong_to_question_meetup() -> None:
    meetup = Meetup(id=1, name="Dallas Python", slug="dallas")
    other = Meetup(id=2, name="Tulsa Python", slug="tulsa")
    now = timezone.now()
    event = Event(id=1, meetup=meetup, date=now.date(), cfp_open_date=now, cfp_close_date=now + timedelta(days=1))
    question = CustomQuestion(meetup=meetup, event=event, label="Audience", field_type="short_text")
    question.clean()
    question.meetup = other
    with pytest.raises(ValidationError, match="Choose an event from this meetup"):
        question.clean()
