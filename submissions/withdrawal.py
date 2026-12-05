# ABOUTME: Resolves private proposal withdrawal links and eligible destinations.
# ABOUTME: Records selective withdrawals using the shared status transition service.

from collections.abc import Iterable
from uuid import UUID

from django.db import transaction
from django.db.models import QuerySet

from reviews.models import StatusChange
from reviews.transitions import is_valid_transition, transition_status

from .models import Submission, SubmissionMeetup, SubmissionStatus


def get_submission_by_token(token: UUID | str) -> Submission | None:
    try:
        parsed_token = UUID(str(token))
    except ValueError:
        return None
    return Submission.objects.filter(withdrawal_token=parsed_token).first()


def withdrawal_targets(submission: Submission) -> QuerySet[SubmissionMeetup]:
    return (
        SubmissionMeetup.objects.filter(submission=submission)
        .select_related("meetup", "event")
        .order_by("meetup__name", "event__name", "pk")
    )


def get_withdrawal_context(submission: Submission) -> list[tuple[SubmissionMeetup, bool]]:
    return [
        (target, is_valid_transition(target.status, SubmissionStatus.WITHDRAWN))
        for target in withdrawal_targets(submission)
    ]


@transaction.atomic
def withdraw_from_meetups(submission: Submission, target_ids: Iterable[int]) -> list[StatusChange]:
    targets = (
        SubmissionMeetup.objects.select_for_update()
        .filter(submission=submission, pk__in=set(target_ids))
        .order_by("pk")
    )
    return [
        transition_status(target, SubmissionStatus.WITHDRAWN, changed_by=None)
        for target in targets
        if is_valid_transition(target.status, SubmissionStatus.WITHDRAWN)
    ]
