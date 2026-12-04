"""URL configuration for timeinout (clock-in-der)."""
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("core.urls")),
    path("", include("accounts.urls")),
    path("", include("attendance.urls")),
    path("", include("reports.urls")),
]
