# ABOUTME: Validates CFP availability and detects duplicate proposals.
# ABOUTME: Keeps duplicate checks scoped to a meetup or a particular event.

from django.core.exceptions import ValidationError

from meetups.models import Event, Meetup

from .models import SubmissionMeetup, SubmissionStatus


def detect_duplicate(email: str, title: str, meetup_id: int, event_id: int | None = None) -> bool:
    targets = SubmissionMeetup.objects.filter(
        submission__speaker_email__iexact=email,
        submission__title=title,
        meetup_id=meetup_id,
    ).exclude(status=SubmissionStatus.WITHDRAWN)
    if event_id is None:
        return targets.filter(event__isnull=True).exists()
    return targets.filter(event_id=event_id).exists()


def validate_cfp_open(meetup: Meetup, event: Event | None = None) -> None:
    if event is not None:
        if event.meetup_id != meetup.pk or not event.cfp_is_open:
            raise ValidationError("This event is no longer accepting proposals.")
    elif not meetup.cfp_is_open:
        raise ValidationError(f"{meetup.name} is no longer accepting proposals.")
