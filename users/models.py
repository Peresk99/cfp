# ABOUTME: Defines the CFP application's custom user model.
# ABOUTME: Stores the flag for organization-wide administration.

from django.contrib.auth.models import AbstractUser
from django.db import models


class CustomUser(AbstractUser):
    is_superadmin = models.BooleanField(default=False)


class MeetupRole(models.Model):
    class Role(models.TextChoices):
        READ = "read", "Read"
        REVIEWER = "reviewer", "Reviewer"
        WRITE = "write", "Write"
        ADMIN = "admin", "Admin"

    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE)
    meetup = models.ForeignKey("meetups.Meetup", on_delete=models.CASCADE)
    role = models.CharField(max_length=8, choices=Role.choices)

    class Meta:
        constraints = (models.UniqueConstraint(fields=("user", "meetup"), name="users_unique_meetup_role"),)

    def __str__(self) -> str:
        return f"{self.user} - {self.meetup} ({self.role})"


ROLE_CHOICES = MeetupRole.Role.choices
ROLE_HIERARCHY = {role: level for level, role in enumerate((*MeetupRole.Role.values, "superadmin"))}
