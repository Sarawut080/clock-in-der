"""URL patterns for the attendance app."""
from django.urls import path

from . import views

urlpatterns = [
    path("", views.worker_view, name="worker"),
    path("clock/", views.clock_submit_view, name="clock"),
    path("me/today/", views.me_today_json_view, name="me_today"),
    path("photos/<str:filename>/", views.photo_serve_view, name="photo_serve"),
]
