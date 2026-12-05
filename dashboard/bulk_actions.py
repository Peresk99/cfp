# ABOUTME: Applies a status change to selected targets within one meetup.
# ABOUTME: Keeps each change and its audit entry atomic through the shared transition service.

import logging
from collections.abc import Iterable
from datetime import date
from typing import TypedDict

from django.db import DatabaseError

from meetups.models import Meetup
from reviews.transitions import transition_status
from submissions.models import SubmissionMeetup
from users.models import CustomUser

logger = logging.getLogger(__name__)


class BulkResult(TypedDict):
    changed: list[int]
    skipped: list[str]
    errors: list[str]


def bulk_change_status(
    submission_meetup_ids: Iterable[int],
    new_status: str,
    changed_by: CustomUser,
    *,
    meetup: Meetup,
    scheduled_date: date | None = None,
) -> BulkResult:
    selected = list(dict.fromkeys(submission_meetup_ids))
    targets = SubmissionMeetup.objects.filter(meetup=meetup, pk__in=selected).select_related("submission").in_bulk()
    result: BulkResult = {"changed": [], "skipped": [], "errors": []}
    for target_id in selected:
        target = targets.get(target_id)
        if target is None:
            result["skipped"].append("Unavailable submission.")
            continue
        try:
            transition_status(target, new_status, changed_by, scheduled_date)
        except ValueError as error:
            result["skipped"].append(f"{target.submission.title}: {error}")
        except SubmissionMeetup.DoesNotExist:
            result["skipped"].append("Unavailable submission.")
        except DatabaseError:
            logger.exception("Could not update submission target %s", target_id)
            result["errors"].append(f"{target.submission.title}: the status could not be saved.")
        else:
            result["changed"].append(target_id)
    return result
