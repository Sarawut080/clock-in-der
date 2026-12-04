"""URL patterns for the core app."""
from django.urls import path

from . import views

urlpatterns = [
    path("health/", views.health_view, name="health"),
]
