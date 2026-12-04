"""Django Admin registration for read-only Attendance (BR4)."""
from __future__ import annotations

from django.contrib import admin
from django.http import HttpRequest

from attendance.models import Attendance


@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    """Read-only admin for append-only attendance records (BR4)."""

    list_display = ("id", "employee", "type", "recorded_at", "photo_path")
    list_filter = ("type", "recorded_at")
    search_fields = ("employee__name", "note")
    list_select_related = ("employee",)
    readonly_fields = ("id", "employee", "type", "recorded_at", "photo_path", "note")
    ordering = ("-recorded_at", "-id")

    def has_change_permission(self, request: HttpRequest, obj: Attendance | None = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: Attendance | None = None) -> bool:
        return False
