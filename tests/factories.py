# ABOUTME: Provides reusable factory fixtures for CFP models.
# ABOUTME: Supplies consistent data for role, meetup, submission, and review tests.

from datetime import timedelta

import factory
from django.contrib.auth.hashers import make_password
from django.utils import timezone
from factory.django import DjangoModelFactory

from core.models import FieldType, GlobalFormField, Organization, StandardOptionalField
from meetups.models import Event, Meetup
from reviews.models import Note, Review, Vote
from submissions.models import CustomQuestion, Submission, SubmissionMeetup
from users.models import CustomUser, MeetupRole


class UserFactory(DjangoModelFactory):
    class Meta:
        model = CustomUser

    username = factory.Sequence(lambda number: f"user-{number}")
    email = factory.LazyAttribute(lambda user: f"{user.username}@example.com")
    password = factory.LazyFunction(lambda: make_password(None))


class SuperAdminFactory(UserFactory):
    is_superadmin = True


class OrganizationFactory(DjangoModelFactory):
    class Meta:
        model = Organization
        django_get_or_create = ("id",)

    id = 1
    name = "PyTexas"


class MeetupFactory(DjangoModelFactory):
    class Meta:
        model = Meetup

    name = factory.Sequence(lambda number: f"Python Meetup {number}")
    slug = factory.Sequence(lambda number: f"python-meetup-{number}")


class EventFactory(DjangoModelFactory):
    class Meta:
        model = Event

    meetup = factory.SubFactory(MeetupFactory)
    name = factory.Sequence(lambda number: f"Python Event {number}")
    slug = factory.Sequence(lambda number: f"python-event-{number}")
    cfp_open_date = factory.LazyFunction(timezone.now)
    cfp_close_date = factory.LazyAttribute(lambda event: event.cfp_open_date + timedelta(days=7))
    date = factory.LazyAttribute(lambda event: event.cfp_close_date.date() + timedelta(days=7))


class GlobalFormFieldFactory(DjangoModelFactory):
    class Meta:
        model = GlobalFormField

    label = factory.Sequence(lambda number: f"Global field {number}")
    field_type = FieldType.SHORT_TEXT


class StandardOptionalFieldFactory(DjangoModelFactory):
    class Meta:
        model = StandardOptionalField

    label = factory.Sequence(lambda number: f"Optional field {number}")
    field_type = FieldType.SHORT_TEXT


class CustomQuestionFactory(DjangoModelFactory):
    class Meta:
        model = CustomQuestion

    event = None
    meetup = factory.Maybe(
        "event",
        yes_declaration=factory.SelfAttribute("event.meetup"),
        no_declaration=factory.SubFactory(MeetupFactory),
    )
    label = factory.Sequence(lambda number: f"Custom question {number}")
    field_type = FieldType.LONG_TEXT


class SubmissionFactory(DjangoModelFactory):
    class Meta:
        model = Submission

    speaker_name = "Alex Rivera"
    speaker_email = factory.Sequence(lambda number: f"speaker-{number}@example.com")
    title = factory.Sequence(lambda number: f"Testing Django Apps {number}")
    abstract = "A short overview of the talk."
    description = "Testing a Django proposal workflow."
    speaker_bio = "Alex builds Python applications."


class SubmissionMeetupFactory(DjangoModelFactory):
    class Meta:
        model = SubmissionMeetup

    submission = factory.SubFactory(SubmissionFactory)
    event = None
    meetup = factory.Maybe(
        "event",
        yes_declaration=factory.SelfAttribute("event.meetup"),
        no_declaration=factory.SubFactory(MeetupFactory),
    )


class MeetupRoleFactory(DjangoModelFactory):
    class Meta:
        model = MeetupRole

    user = factory.SubFactory(UserFactory)
    meetup = factory.SubFactory(MeetupFactory)
    role = MeetupRole.Role.READ


class ReviewFactory(DjangoModelFactory):
    class Meta:
        model = Review

    submission_meetup = factory.SubFactory(SubmissionMeetupFactory)
    reviewer = factory.SubFactory(UserFactory)
    vote = Vote.THUMBS_UP


class NoteFactory(DjangoModelFactory):
    class Meta:
        model = Note

    submission_meetup = factory.SubFactory(SubmissionMeetupFactory)
    author = factory.SubFactory(UserFactory)
    body = "Confirm the proposed talk length."
