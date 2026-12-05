# ABOUTME: Routes organizers to their dashboard and individual meetups.
# ABOUTME: Keeps dashboard route names available to navigation and later views.

from django.urls import path

from .review_views import AddNoteView, AttachmentView, ChangeStatusView, SubmissionDetailView, VoteView
from .views import BulkActionView, DashboardHomeView, ExportView, MeetupDashboardView

app_name = "dashboard"
submission_path = "meetups/<slug:slug>/submissions/<int:target_id>/"
urlpatterns = [
    path("", DashboardHomeView.as_view(), name="home"),
    path("meetups/<slug:slug>/", MeetupDashboardView.as_view(), name="meetup"),
    path("meetups/<slug:slug>/bulk/", BulkActionView.as_view(), name="meetup-bulk"),
    path("meetups/<slug:slug>/export/", ExportView.as_view(), name="meetup-export"),
    path(submission_path, SubmissionDetailView.as_view(), name="submission-detail"),
    path(f"{submission_path}vote/", VoteView.as_view(), name="submission-vote"),
    path(f"{submission_path}notes/", AddNoteView.as_view(), name="submission-note"),
    path(f"{submission_path}status/", ChangeStatusView.as_view(), name="submission-status"),
    path(f"{submission_path}files/<int:response_id>/", AttachmentView.as_view(), name="submission-file"),
]
