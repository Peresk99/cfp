# ABOUTME: Resolves a user's access level for a specific meetup.
# ABOUTME: Implements the shared role hierarchy for dashboard authorization.

from django.contrib.auth.models import AnonymousUser

from meetups.models import Meetup

from .models import ROLE_HIERARCHY, CustomUser, MeetupRole


def get_user_role(user: CustomUser | AnonymousUser, meetup: Meetup) -> str | None:
    if not isinstance(user, CustomUser) or not user.is_active:
        return None
    if user.is_superadmin:
        return "superadmin"
    return MeetupRole.objects.filter(user=user, meetup=meetup).values_list("role", flat=True).first()


def has_meetup_role(user: CustomUser | AnonymousUser, meetup: Meetup, required_role: str) -> bool:
    minimum_level = ROLE_HIERARCHY[required_role]
    role = get_user_role(user, meetup)
    return role is not None and ROLE_HIERARCHY.get(role, -1) >= minimum_level
