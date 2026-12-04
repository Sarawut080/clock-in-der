"""Append-only Attendance model (BR1, BR2, BR4)."""
from __future__ import annotations

from django.db import models
from django.utils import timezone


class Attendance(models.Model):
    """Append-only clock-in / clock-out event (BR1, BR2, BR4)."""

    class EventType(models.TextChoices):
        IN = "in", "เข้างาน"
        OUT = "out", "ออกงาน"

    id = models.AutoField(primary_key=True)
    employee = models.ForeignKey(
        "accounts.Employee",
        on_delete=models.PROTECT,
        related_name="attendances",
        verbose_name="พนักงาน",
    )
    type = models.CharField(
        max_length=8,
        choices=EventType.choices,
        verbose_name="ประเภท",
    )
    recorded_at = models.DateTimeField(
        default=timezone.now,
        verbose_name="เวลาที่บันทึก",
    )
    photo_path = models.TextField(verbose_name="ไฟล์รูปถ่าย")
    note = models.TextField(null=True, blank=True, verbose_name="หมายเหตุ")

    class Meta:
        db_table = "attendance"
        ordering = ["recorded_at", "id"]
        verbose_name = "บันทึกเวลา"
        verbose_name_plural = "บันทึกเวลา"
        indexes = [
            models.Index(
                fields=["employee", "recorded_at"],
                name="idx_attendance_emp_date",
            ),
            models.Index(
                fields=["recorded_at"],
                name="idx_attendance_recorded_at",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(type__in=["in", "out"]),
                name="attendance_type_valid",
            ),
        ]

    @property
    def is_in(self) -> bool:
        return self.type == self.EventType.IN

    def __str__(self) -> str:
        local_dt = timezone.localtime(self.recorded_at)
        return f"{self.employee.name} - {self.type} ({local_dt:%Y-%m-%d %H:%M})"
