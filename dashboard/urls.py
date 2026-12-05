# ABOUTME: Routes organizers to their dashboard and individual meetups.
# ABOUTME: Keeps dashboard route names available to navigation and later views.

from django.urls import path

from .views import DashboardHomeView, MeetupDashboardView

app_name = "dashboard"
urlpatterns = [
    path("", DashboardHomeView.as_view(), name="home"),
    path("meetups/<slug:slug>/", MeetupDashboardView.as_view(), name="meetup"),
]
