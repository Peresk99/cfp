# ABOUTME: Defines the public home page and Django admin routes.
# ABOUTME: Keeps the initial URL configuration small.

from django.contrib import admin
from django.urls import path
from django.views.generic import TemplateView

urlpatterns = [
    path("", TemplateView.as_view(template_name="home.html"), name="home"),
    path("admin/", admin.site.urls),
]
