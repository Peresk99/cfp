# ABOUTME: Checks shared test factories create consistent model relationships.
# ABOUTME: Keeps fixture setup dependable for later dashboard and form tests.

import pytest

from .factories import (
    CustomQuestionFactory,
    EventFactory,
    GlobalFormFieldFactory,
    NoteFactory,
    OrganizationFactory,
    ReviewFactory,
    StandardOptionalFieldFactory,
)


@pytest.mark.django_db
def test_shared_factories_create_consistent_records() -> None:
    assert OrganizationFactory.create().pk == OrganizationFactory.create().pk
    assert GlobalFormFieldFactory.create().pk
    assert StandardOptionalFieldFactory.create().pk

    event = EventFactory.create()
    question = CustomQuestionFactory.create(event=event)
    note = NoteFactory.create(submission_meetup__event=event)
    review = ReviewFactory.create(submission_meetup=note.submission_meetup)

    assert question.meetup == event.meetup
    assert review.submission_meetup.meetup == event.meetup
    assert not review.reviewer.has_usable_password()
