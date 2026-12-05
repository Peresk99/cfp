# ABOUTME: Builds the meetup-scoped submission list and vote counts.
# ABOUTME: Shares filtering and ordering with dashboard exports.

from collections.abc import Mapping
from datetime import date

from django.db.models import Count, F, Q, QuerySet
from django.db.models.functions import Lower
from django.utils.dateparse import parse_date

from meetups.models import Meetup
from reviews.models import Vote
from submissions.models import SubmissionMeetup, SubmissionStatus

SORT_CHOICES = {
    "newest": "Newest first",
    "oldest": "Oldest first",
    "title": "Title A–Z",
    "votes": "Highest net votes",
}
SORT_COLUMNS = {
    "newest": "-submission__created_at",
    "oldest": "submission__created_at",
    "title": "sort_title",
    "votes": "-net_votes",
}


def parse_filter_date(value: str) -> date | None:
    try:
        return parse_date(value) if len(value) == 10 else None
    except ValueError:
        return None


def filter_submissions(meetup: Meetup, params: Mapping[str, str]) -> QuerySet[SubmissionMeetup]:
    queryset = SubmissionMeetup.objects.filter(meetup=meetup).select_related("submission", "event")
    status = params.get("status", "")
    if status in SubmissionStatus.values:
        queryset = queryset.filter(status=status)

    search = params.get("q", "").strip()[:200]
    if search:
        queryset = queryset.filter(
            Q(submission__title__icontains=search) | Q(submission__speaker_name__icontains=search)
        )

    start = parse_filter_date(params.get("date_from", ""))
    end = parse_filter_date(params.get("date_to", ""))
    if start is not None:
        queryset = queryset.filter(submission__created_at__date__gte=start)
    if end is not None:
        queryset = queryset.filter(submission__created_at__date__lte=end)

    queryset = queryset.annotate(
        thumbs_up_count=Count("reviews", filter=Q(reviews__vote=Vote.THUMBS_UP)),
        thumbs_down_count=Count("reviews", filter=Q(reviews__vote=Vote.THUMBS_DOWN)),
    )
    sort = params.get("sort_by", "newest")
    if sort == "votes":
        queryset = queryset.annotate(net_votes=F("thumbs_up_count") - F("thumbs_down_count"))
    elif sort == "title":
        queryset = queryset.annotate(sort_title=Lower("submission__title"))
    return queryset.order_by(SORT_COLUMNS.get(sort, SORT_COLUMNS["newest"]), "pk")
