# ABOUTME: Defines the custom proposal questions attached to meetups and events.
# ABOUTME: Validates question scope before the form configuration is saved.

from typing import Any
from uuid import uuid4

from django.core.exceptions import ValidationError
from django.db import models

from core.models import FIELD_TYPE_CHOICES, GlobalFormField, StandardOptionalField
from meetups.models import Event, Meetup


class CustomQuestion(models.Model):
    meetup = models.ForeignKey(Meetup, on_delete=models.CASCADE)
    event = models.ForeignKey(Event, on_delete=models.CASCADE, null=True, blank=True)
    label = models.CharField(max_length=200)
    field_type = models.CharField(max_length=20, choices=FIELD_TYPE_CHOICES)
    is_required = models.BooleanField(default=False)
    options = models.JSONField(default=list, blank=True)
    sort_order = models.IntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("sort_order", "pk")

    def clean(self) -> None:
        super().clean()
        event = self.event
        if event is not None and event.meetup_id != self.meetup_id:
            raise ValidationError({"event": "Choose an event from this meetup."})

    def __str__(self) -> str:
        return self.label


class SubmissionStatus(models.TextChoices):
    SUBMITTED = "submitted", "Submitted"
    UNDER_REVIEW = "under_review", "Under review"
    ACCEPTED = "accepted", "Accepted"
    REJECTED = "rejected", "Rejected"
    WAITLISTED = "waitlisted", "Waitlisted"
    WITHDRAWN = "withdrawn", "Withdrawn"
    EMAIL_SENT = "email_sent", "Email sent"
    SPEAKER_ACCEPTED = "speaker_accepted", "Speaker accepted"
    SCHEDULED = "scheduled", "Scheduled"
    PRESENTED = "presented", "Presented"


STATUS_CHOICES = SubmissionStatus.choices


class Submission(models.Model):
    speaker_name = models.CharField(max_length=200)
    speaker_email = models.EmailField()
    title = models.CharField(max_length=255)
    abstract = models.TextField()
    description = models.TextField()
    speaker_bio = models.TextField()
    withdrawal_token = models.UUIDField(default=uuid4, unique=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"{self.title} by {self.speaker_name}"


class SubmissionMeetup(models.Model):
    submission = models.ForeignKey(Submission, on_delete=models.CASCADE, related_name="targets")
    meetup = models.ForeignKey(Meetup, on_delete=models.CASCADE)
    event = models.ForeignKey(Event, on_delete=models.CASCADE, blank=True, null=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=SubmissionStatus.SUBMITTED)
    scheduled_date = models.DateField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = (
            models.UniqueConstraint(
                fields=("submission", "meetup"),
                condition=models.Q(event__isnull=True),
                name="submissions_unique_meetup_target",
            ),
            models.UniqueConstraint(
                fields=("submission", "meetup", "event"),
                name="submissions_unique_event_target",
            ),
        )

    def clean(self) -> None:
        super().clean()
        if self.event_id is not None:
            event_meetup_id = Event.objects.filter(pk=self.event_id).values_list("meetup_id", flat=True).first()
            if event_meetup_id != self.meetup_id:
                raise ValidationError({"event": "Choose an event from this meetup."})

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.clean()
        super().save(*args, **kwargs)


class SubmissionFieldResponse(models.Model):
    submission = models.ForeignKey(Submission, on_delete=models.CASCADE, related_name="field_responses")
    global_field = models.ForeignKey(GlobalFormField, on_delete=models.PROTECT, blank=True, null=True)
    standard_field = models.ForeignKey(StandardOptionalField, on_delete=models.PROTECT, blank=True, null=True)
    custom_question = models.ForeignKey(CustomQuestion, on_delete=models.PROTECT, blank=True, null=True)
    value_text = models.TextField(blank=True)
    value_file = models.FileField(upload_to="submissions/", blank=True)

    class Meta:
        constraints = (
            models.CheckConstraint(
                condition=(
                    models.Q(global_field__isnull=False, standard_field__isnull=True, custom_question__isnull=True)
                    | models.Q(global_field__isnull=True, standard_field__isnull=False, custom_question__isnull=True)
                    | models.Q(global_field__isnull=True, standard_field__isnull=True, custom_question__isnull=False)
                ),
                name="submissions_response_exactly_one_field",
            ),
        )

    def clean(self) -> None:
        super().clean()
        field_ids = (self.global_field_id, self.standard_field_id, self.custom_question_id)
        if sum(field_id is not None for field_id in field_ids) != 1:
            raise ValidationError("A response must reference exactly one proposal field.")

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.full_clean()
        super().save(*args, **kwargs)


class FileUpload(models.Model):
    submission = models.ForeignKey(Submission, on_delete=models.CASCADE, related_name="uploads")
    field_response = models.ForeignKey(SubmissionFieldResponse, on_delete=models.CASCADE, related_name="uploads")
    file = models.FileField(upload_to="uploads/")
    original_filename = models.CharField(max_length=255)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def clean(self) -> None:
        super().clean()
        if self.field_response_id is not None:
            response_submission_id = (
                SubmissionFieldResponse.objects.filter(pk=self.field_response_id)
                .values_list("submission_id", flat=True)
                .first()
            )
            if response_submission_id != self.submission_id:
                raise ValidationError({"field_response": "Choose a field response from the same submission."})

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.full_clean()
        super().save(*args, **kwargs)
