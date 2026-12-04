"""Employee account model with PIN authentication and role-based access."""
from __future__ import annotations

from django.db import models


class EmployeeQuerySet(models.QuerySet):
    """Custom QuerySet for Employee model."""

    def active(self) -> EmployeeQuerySet:
        return self.filter(is_active=True)

    def bosses(self) -> EmployeeQuerySet:
        return self.filter(role=Employee.Role.BOSS)


class Employee(models.Model):
    """Employee account with PIN authentication and role-based access."""

    class Role(models.TextChoices):
        WORKER = "worker", "พนักงาน"
        BOSS = "boss", "เจ้านาย"

    id = models.AutoField(primary_key=True)
    name = models.TextField(verbose_name="ชื่อ-นามสกุล")
    role = models.CharField(
        max_length=16,
        choices=Role.choices,
        default=Role.WORKER,
        verbose_name="บทบาท",
    )
    is_active = models.BooleanField(default=True, verbose_name="ใช้งานอยู่")
    pin_hash = models.TextField(null=True, blank=True, verbose_name="แฮช PIN")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="สร้างเมื่อ")

    objects = EmployeeQuerySet.as_manager()

    class Meta:
        db_table = "employees"
        ordering = ["name", "id"]
        verbose_name = "พนักงาน"
        verbose_name_plural = "พนักงาน"

    @property
    def is_boss(self) -> bool:
        return self.role == self.Role.BOSS

    def __str__(self) -> str:
        return self.name
