# ABOUTME: Defines the public CFP routes and Django admin route.
# ABOUTME: Serves branding uploads locally during development.

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import path
from django.views.generic import TemplateView

from core.views import landing
from meetups.views import event_detail, meetup_detail

urlpatterns = [
    path("", landing, name="landing"),
    path("submit/", TemplateView.as_view(template_name="core/submissions_pending.html"), name="submit"),
    path("meetups/<slug:slug>/", meetup_detail, name="meetup-detail"),
    path("meetups/<slug:meetup_slug>/events/<slug:event_slug>/", event_detail, name="event-detail"),
    path("admin/", admin.site.urls),
]

for branding_directory in ("organization", "meetups"):
    urlpatterns += static(
        f"{settings.MEDIA_URL}{branding_directory}/", document_root=settings.MEDIA_ROOT / branding_directory
    )
