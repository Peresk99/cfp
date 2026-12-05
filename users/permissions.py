# ABOUTME: Resolves a user's access level for a specific meetup.
# ABOUTME: Implements the shared role hierarchy for dashboard authorization.

from django.contrib.auth.models import AnonymousUser

from meetups.models import Meetup

from .models import ROLE_HIERARCHY, CustomUser, MeetupRole

DashboardUser = CustomUser | AnonymousUser
Role = MeetupRole.Role


def is_super_admin(user: DashboardUser) -> bool:
    return isinstance(user, CustomUser) and user.is_active and user.is_superadmin


def get_user_role(user: DashboardUser, meetup: Meetup) -> str | None:
    if not isinstance(user, CustomUser) or not user.is_active:
        return None
    if is_super_admin(user):
        return "superadmin"
    return MeetupRole.objects.filter(user=user, meetup=meetup).values_list("role", flat=True).first()


def has_meetup_role(user: DashboardUser, meetup: Meetup, required_role: str) -> bool:
    minimum_level = ROLE_HIERARCHY[required_role]
    role = get_user_role(user, meetup)
    return role is not None and ROLE_HIERARCHY.get(role, -1) >= minimum_level


def can_view_submissions(user: DashboardUser, meetup: Meetup) -> bool:
    return has_meetup_role(user, meetup, Role.READ)


def can_vote(user: DashboardUser, meetup: Meetup) -> bool:
    return has_meetup_role(user, meetup, Role.REVIEWER)


def can_add_notes(user: DashboardUser, meetup: Meetup) -> bool:
    return has_meetup_role(user, meetup, Role.REVIEWER)


def can_manage_submissions(user: DashboardUser, meetup: Meetup) -> bool:
    return has_meetup_role(user, meetup, Role.WRITE)


def can_export(user: DashboardUser, meetup: Meetup) -> bool:
    return has_meetup_role(user, meetup, Role.WRITE)


def can_manage_meetup_settings(user: DashboardUser, meetup: Meetup) -> bool:
    return has_meetup_role(user, meetup, Role.ADMIN)


def can_manage_events(user: DashboardUser, meetup: Meetup) -> bool:
    return has_meetup_role(user, meetup, Role.ADMIN)


def can_manage_roles(user: DashboardUser, meetup: Meetup, role: str = Role.REVIEWER) -> bool:
    """Check whether the actor may assign or remove the specified meetup role."""
    if role == Role.REVIEWER:
        return has_meetup_role(user, meetup, Role.WRITE)
    if role in (Role.READ, Role.WRITE):
        return has_meetup_role(user, meetup, Role.ADMIN)
    return role == Role.ADMIN and is_super_admin(user)
