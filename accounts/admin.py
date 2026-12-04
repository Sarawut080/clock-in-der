"""Django Admin registration for Employee."""
from __future__ import annotations

from django.contrib import admin, messages
from django.db.models import QuerySet
from django.http import HttpRequest

from accounts.models import Employee
from accounts.services import PinHasher


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "role", "is_active", "created_at")
    list_filter = ("role", "is_active")
    search_fields = ("name",)
    readonly_fields = ("pin_hash", "created_at")
    ordering = ("name", "id")
    actions = ["reset_pin_to_default"]

    @admin.action(description="รีเซ็ต PIN เป็น 123456 ให้พนักงานที่เลือก")
    def reset_pin_to_default(self, request: HttpRequest, queryset: QuerySet[Employee]) -> None:
        hasher = PinHasher()
        count = 0
        for emp in queryset:
            emp.pin_hash = hasher.hash("123456")
            emp.save(update_fields=["pin_hash"])
            count += 1
        self.message_user(
            request,
            f"รีเซ็ต PIN เป็น 123456 ให้พนักงาน {count} คนเรียบร้อยแล้ว",
            level=messages.SUCCESS,
        )
