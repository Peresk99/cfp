# ABOUTME: Defines the public CFP routes and Django admin route.
# ABOUTME: Serves branding uploads locally during development.

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from core.views import landing
from meetups.views import event_detail, meetup_detail
from submissions.views import confirmation, dynamic_fields_view, multi_submit
from submissions.withdrawal_views import withdrawal, withdrawal_confirmation

urlpatterns = [
    path("", landing, name="landing"),
    path("submit/", multi_submit, name="submit"),
    path("submit/dynamic-fields/", dynamic_fields_view, name="dynamic-fields"),
    path("meetups/<slug:slug>/", meetup_detail, name="meetup-detail"),
    path("meetups/<slug:meetup_slug>/events/<slug:event_slug>/", event_detail, name="event-detail"),
    path("submit/confirmation/<uuid:token>/", confirmation, name="submission-confirmation"),
    path("meetups/<slug:slug>/submit/", meetup_detail, name="meetup-submit"),
    path("meetups/<slug:meetup_slug>/events/<slug:event_slug>/submit/", event_detail, name="event-submit"),
    path("withdraw/<uuid:token>/", withdrawal, name="withdrawal"),
    path("withdraw/<uuid:token>/confirmation/", withdrawal_confirmation, name="withdrawal-confirmation"),
    path("accounts/", include("allauth.urls")),
    path("dashboard/", include("dashboard.urls")),
    path("admin/", admin.site.urls),
]

for branding_directory in ("organization", "meetups"):
    urlpatterns += static(
        f"{settings.MEDIA_URL}{branding_directory}/", document_root=settings.MEDIA_ROOT / branding_directory
    )
