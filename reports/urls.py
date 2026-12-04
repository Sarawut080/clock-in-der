"""URL patterns for the reports app."""
from django.urls import path

from . import views

urlpatterns = [
    path("boss/", views.boss_dashboard_view, name="boss"),
]
