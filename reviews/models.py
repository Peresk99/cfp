# ABOUTME: Stores reviewer votes, internal notes, and status audit entries.
# ABOUTME: Keeps all review activity scoped to a single submission target.

from django.db import models
from django.db.models import Count, Q

from submissions.models import STATUS_CHOICES, SubmissionMeetup
from users.models import CustomUser


class Vote(models.TextChoices):
    THUMBS_UP = "thumbs_up", "Thumbs up"
    THUMBS_DOWN = "thumbs_down", "Thumbs down"


VOTE_CHOICES = Vote.choices


class Review(models.Model):
    submission_meetup = models.ForeignKey(SubmissionMeetup, on_delete=models.CASCADE, related_name="reviews")
    reviewer = models.ForeignKey(CustomUser, on_delete=models.CASCADE)
    vote = models.CharField(max_length=11, choices=VOTE_CHOICES)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = (
            models.UniqueConstraint(fields=("submission_meetup", "reviewer"), name="reviews_unique_reviewer_vote"),
            models.CheckConstraint(condition=Q(vote__in=Vote.values), name="reviews_valid_vote"),
        )


def vote_summary(submission_meetup: SubmissionMeetup) -> dict[str, int]:
    return Review.objects.filter(submission_meetup=submission_meetup).aggregate(
        thumbs_up=Count("pk", filter=Q(vote=Vote.THUMBS_UP)),
        thumbs_down=Count("pk", filter=Q(vote=Vote.THUMBS_DOWN)),
    )


class Note(models.Model):
    submission_meetup = models.ForeignKey(SubmissionMeetup, on_delete=models.CASCADE, related_name="notes")
    author = models.ForeignKey(CustomUser, on_delete=models.CASCADE)
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at", "pk")


class StatusChange(models.Model):
    submission_meetup = models.ForeignKey(SubmissionMeetup, on_delete=models.CASCADE, related_name="status_changes")
    changed_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True)
    old_status = models.CharField(max_length=20, choices=STATUS_CHOICES)
    new_status = models.CharField(max_length=20, choices=STATUS_CHOICES)
    changed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-changed_at", "-pk")
