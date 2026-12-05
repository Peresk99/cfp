# ABOUTME: Defines proposal status transitions and records their audit history.
# ABOUTME: Uses a conditional update to guard against conflicting changes.

from datetime import date

from django.db import transaction
from django.utils import timezone

from submissions.models import SubmissionMeetup
from submissions.models import SubmissionStatus as Status
from users.models import CustomUser

from .models import StatusChange

VALID_TRANSITIONS: dict[str, tuple[str, ...]] = {
    Status.SUBMITTED: (Status.UNDER_REVIEW, Status.WITHDRAWN),
    Status.UNDER_REVIEW: (Status.ACCEPTED, Status.REJECTED, Status.WAITLISTED, Status.WITHDRAWN),
    Status.ACCEPTED: (Status.EMAIL_SENT, Status.WITHDRAWN),
    Status.REJECTED: (Status.UNDER_REVIEW,),
    Status.WAITLISTED: (Status.UNDER_REVIEW, Status.ACCEPTED, Status.WITHDRAWN),
    Status.EMAIL_SENT: (Status.SPEAKER_ACCEPTED, Status.WITHDRAWN),
    Status.SPEAKER_ACCEPTED: (Status.SCHEDULED, Status.WITHDRAWN),
    Status.SCHEDULED: (Status.PRESENTED, Status.WITHDRAWN),
    Status.PRESENTED: (),
    Status.WITHDRAWN: (),
}


def is_valid_transition(from_status: str, to_status: str) -> bool:
    return to_status in VALID_TRANSITIONS.get(from_status, ())


def transition_status(
    submission_meetup: SubmissionMeetup,
    new_status: str,
    changed_by: CustomUser | None,
    scheduled_date: date | None = None,
) -> StatusChange:
    with transaction.atomic():
        target = SubmissionMeetup.objects.get(pk=submission_meetup.pk)
        old_status = target.status
        if not is_valid_transition(old_status, new_status):
            raise ValueError(f"Cannot change status from {old_status} to {new_status}.")
        if new_status == Status.SCHEDULED and scheduled_date is None:
            raise ValueError("A scheduled date is required to schedule a proposal.")

        updated_at = timezone.now()
        new_date = scheduled_date if scheduled_date is not None else target.scheduled_date
        updated = SubmissionMeetup.objects.filter(pk=target.pk, status=old_status).update(
            status=new_status, scheduled_date=new_date, updated_at=updated_at
        )
        if not updated:
            raise ValueError("The status changed during this update. Refresh and try again.")
        change = StatusChange.objects.create(
            submission_meetup=submission_meetup, changed_by=changed_by, old_status=old_status, new_status=new_status
        )

    submission_meetup.status = new_status
    submission_meetup.scheduled_date = new_date
    submission_meetup.updated_at = updated_at
    return change
