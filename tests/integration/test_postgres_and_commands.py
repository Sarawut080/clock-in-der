"""Integration tests for PostgreSQL constraints/triggers and Django management commands."""
from __future__ import annotations

import datetime as dt
from io import StringIO
from unittest.mock import patch

import pytest
from django.core.management import CommandError, call_command
from django.db import DatabaseError, IntegrityError, connection, transaction

from accounts.models import Employee
from accounts.services import PinHasher
from attendance.models import Attendance
from tests.helpers import BKK


@pytest.mark.django_db
class TestPostgresConstraintsAndTriggers:
    def test_idx_employees_name_rejects_normalized_duplicate(self, make_employee):
        make_employee(name="Somchai Jaidee", pin="123456")

        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Employee.objects.create(
                    name="  SOMCHAI   jaidee ",
                    role=Employee.Role.WORKER,
                    is_active=True,
                    pin_hash=PinHasher().hash("654321"),
                )

    def test_attendance_trigger_blocks_update_and_delete(self, make_employee):
        emp = make_employee(name="สมหญิง รักงาน", pin="123456")
        ev = Attendance.objects.create(
            employee=emp,
            type=Attendance.EventType.IN,
            recorded_at=dt.datetime(2026, 10, 25, 8, 0, tzinfo=BKK),
            photo_path="test.jpg",
        )

        # UPDATE must raise DatabaseError (BR4 append-only)
        with pytest.raises(DatabaseError, match="append-only"):
            with transaction.atomic():
                Attendance.objects.filter(pk=ev.pk).update(note="tampered")

        # DELETE must raise DatabaseError (BR4 append-only)
        with pytest.raises(DatabaseError, match="append-only"):
            with transaction.atomic():
                ev.delete()


@pytest.mark.django_db
class TestManagementCommands:
    def test_seed_demo_populates_5_employees_and_refuses_non_empty_db(self, settings):
        out = StringIO()
        call_command("seed_demo", stdout=out)

        assert Employee.objects.count() == 5
        boss = Employee.objects.get(name="สมชาย ใจดี")
        assert boss.role == Employee.Role.BOSS
        assert boss.is_active is True
        assert Employee.objects.filter(is_active=False).count() == 1
        assert Attendance.objects.count() > 0

        # Refuses to run again on non-empty DB
        with pytest.raises(CommandError):
            call_command("seed_demo")

    def test_seed_demo_between_01_00_and_04_59_creates_no_orphan_out(self, settings):
        early_morning = dt.datetime(2026, 12, 4, 2, 30, 0, tzinfo=BKK)
        with patch("core.management.commands.seed_demo.timezone.localtime", return_value=early_morning):
            call_command("seed_demo", stdout=StringIO())

        today_start = dt.datetime(2026, 12, 4, 0, 0, 0, tzinfo=BKK)
        today_end = dt.datetime(2026, 12, 5, 0, 0, 0, tzinfo=BKK)
        today_events = list(
            Attendance.objects.filter(recorded_at__gte=today_start, recorded_at__lt=today_end)
            .order_by("recorded_at", "id")
        )
        # Neither somchai (-200m -> yesterday) nor wichai (-300m -> yesterday) should leave an orphan 'out' today
        assert all(ev.type != Attendance.EventType.OUT for ev in today_events)

    def test_reset_pin_updates_hash_and_warns_for_inactive(self, make_employee):
        active = make_employee(name="สมหญิง รักงาน", pin="111111", is_active=True)
        inactive = make_employee(name="ปรีชา ลาออกแล้ว", pin="111111", is_active=False)

        out_active = StringIO()
        call_command("reset_pin", "สมหญิง รักงาน", "--pin", "999888", stdout=out_active)
        active.refresh_from_db()
        assert PinHasher().verify("999888", active.pin_hash) is True
        assert "คำเตือน" not in out_active.getvalue()

        out_inactive = StringIO()
        call_command("reset_pin", "ปรีชา ลาออกแล้ว", "--pin", "777666", stdout=out_inactive)
        inactive.refresh_from_db()
        assert PinHasher().verify("777666", inactive.pin_hash) is True
        assert "คำเตือน" in out_inactive.getvalue()

        with pytest.raises(CommandError):
            call_command("reset_pin", "ไม่มีชื่อนี้", "--pin", "123456")

    @pytest.mark.django_db(transaction=True)
    def test_wipe_data_requires_exact_db_name_and_truncates_cleanly(self, make_employee, settings):
        emp = make_employee(name="สมหญิง รักงาน", pin="123456")
        Attendance.objects.create(
            employee=emp,
            type=Attendance.EventType.IN,
            recorded_at=dt.datetime(2026, 10, 25, 8, 0, tzinfo=BKK),
            photo_path="sample.jpg",
        )
        settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        photo = settings.UPLOAD_DIR / "sample.jpg"
        photo.write_bytes(b"abc")
        gitkeep = settings.UPLOAD_DIR / ".gitkeep"
        gitkeep.write_text("", encoding="utf-8")

        # Wrong confirmation fails
        with pytest.raises(CommandError):
            call_command("wipe_data", "--confirm", "wrong_db")
        assert Employee.objects.count() == 1

        with connection.cursor() as cursor:
            cursor.execute("SELECT current_database()")
            db_name = cursor.fetchone()[0]
        assert db_name.endswith("_test")

        # Exact confirmation + --photos truncates DB and deletes photos (keeping .gitkeep)
        call_command("wipe_data", "--confirm", db_name, "--photos", stdout=StringIO())
        assert Employee.objects.count() == 0
        assert Attendance.objects.count() == 0
        assert not photo.exists()
        assert gitkeep.exists()
