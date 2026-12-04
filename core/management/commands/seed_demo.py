"""Management command: seed_demo — populate demo employees and 7-day attendance history."""
from __future__ import annotations

import datetime as dt
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts.models import Employee
from accounts.services import PinHasher
from attendance.models import Attendance


class Command(BaseCommand):
    help = "ใส่พนักงานเดโม 5 คน (สมชาย=boss, 3 active worker, 1 inactive worker, PIN 123456) ลงฐานข้อมูลที่ว่างเปล่า"

    DEMO_PIN = "123456"
    EMPLOYEES: list[tuple[str, str, bool]] = [
        ("สมชาย ใจดี", Employee.Role.BOSS, True),
        ("สมหญิง รักงาน", Employee.Role.WORKER, True),
        ("วิชัย ตั้งใจ", Employee.Role.WORKER, True),
        ("มานี มีสุข", Employee.Role.WORKER, True),
        ("ปรีชา ลาออกแล้ว", Employee.Role.WORKER, False),
    ]
    PATTERNS: list[list[tuple[str, str | None]]] = [
        [("08:02", "17:05")],  # OK
        [("09:15", "16:20")],  # SHORT
        [("08:00", "17:30")],  # OK
        [("08:10", None)],     # INCOMPLETE
        [("07:55", "15:45")],  # SHORT
    ]

    def _write_placeholder_photo(self, upload_dir: Path, filename: str, label: str, hue: int) -> None:
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="480" height="640" viewBox="0 0 480 640">\n'
            f'<rect width="480" height="640" fill="hsl({hue},30%,82%)"/>\n'
            f'<circle cx="240" cy="250" r="110" fill="hsl({hue},25%,62%)"/>\n'
            f'<rect x="90" y="390" width="300" height="260" rx="150" fill="hsl({hue},25%,62%)"/>\n'
            f'<text x="240" y="600" font-family="sans-serif" font-size="28" text-anchor="middle" fill="#1A2747">{label}</text>\n'
            f"</svg>"
        )
        (upload_dir / filename).write_text(svg, encoding="utf-8")

    @transaction.atomic
    def handle(self, *args, **options) -> None:
        if Employee.objects.exists() or Attendance.objects.exists():
            raise CommandError(
                "ฐานข้อมูลนี้มีข้อมูลแล้ว — seed_demo ใช้ได้กับฐานข้อมูลว่างเปล่าเท่านั้น (กันเดโมปนข้อมูลจริง)"
            )

        upload_dir = Path(settings.UPLOAD_DIR)
        upload_dir.mkdir(parents=True, exist_ok=True)

        demo_hash = PinHasher().hash(self.DEMO_PIN)
        created_employees: list[Employee] = []
        for name, role, is_active in self.EMPLOYEES:
            created_employees.append(
                Employee.objects.create(
                    name=name,
                    role=role,
                    is_active=is_active,
                    pin_hash=demo_hash,
                )
            )

        now = timezone.localtime().replace(microsecond=0)
        today = now.date()
        tz = timezone.get_current_timezone()

        planned: list[tuple[dt.datetime, Employee, str, str]] = []

        # 1. Past 7 days for active workers
        active_workers = [e for e in created_employees if e.is_active]
        for days_ago in range(7, 0, -1):
            day = today - dt.timedelta(days=days_ago)
            for idx, emp in enumerate(active_workers):
                if (days_ago + idx) % 6 == 0:
                    continue
                for t_in, t_out in self.PATTERNS[(days_ago + idx) % len(self.PATTERNS)]:
                    for event_type, hhmm in ((Attendance.EventType.IN, t_in), (Attendance.EventType.OUT, t_out)):
                        if hhmm is None:
                            continue
                        at = dt.datetime.combine(day, dt.time.fromisoformat(hhmm), tzinfo=tz)
                        filename = f"seed_{emp.id}_{day:%Y%m%d}_{hhmm.replace(':', '')}.svg"
                        self._write_placeholder_photo(upload_dir, filename, f"{emp.name} {hhmm}", 200 + emp.id * 30)
                        planned.append((at, emp, event_type, filename))

        # 2. Today's demo events — fix 01:00-04:59 orphan 'out' bug:
        #    if 'in' falls on yesterday, skip BOTH 'in' and 'out' for that employee today.
        somchai = created_employees[0]  # boss, open IN (INCOMPLETE)
        wichai = created_employees[2]   # worker, completed SHORT round
        today_plans: list[tuple[Employee, int, int | None]] = [
            (wichai, -300, -60),
            (somchai, -200, None),
        ]
        for emp, in_offset, out_offset in today_plans:
            in_at = now + dt.timedelta(minutes=in_offset)
            if in_at.date() != today:
                # Avoid creating an orphan 'out' when seeded between 00:00 and 04:59
                continue
            in_name = f"seed_{emp.id}_today_in.svg"
            self._write_placeholder_photo(upload_dir, in_name, f"วันนี้ {in_at:%H:%M}", 200 + emp.id * 30)
            planned.append((in_at, emp, Attendance.EventType.IN, in_name))

            if out_offset is not None:
                out_at = now + dt.timedelta(minutes=out_offset)
                if out_at.date() == today and out_at > in_at:
                    out_name = f"seed_{emp.id}_today_out.svg"
                    self._write_placeholder_photo(upload_dir, out_name, f"วันนี้ {out_at:%H:%M}", 200 + emp.id * 30)
                    planned.append((out_at, emp, Attendance.EventType.OUT, out_name))

        # 3. Expired photos (>1 year ago) to demonstrate missing-photo UI (D8)
        old_day = today - dt.timedelta(days=400)
        planned.append((dt.datetime.combine(old_day, dt.time(8, 0), tzinfo=tz), somchai, Attendance.EventType.IN, "deleted_old_in.jpg"))
        planned.append((dt.datetime.combine(old_day, dt.time(17, 0), tzinfo=tz), somchai, Attendance.EventType.OUT, "deleted_old_out.jpg"))

        # Insert in chronological order
        for at, emp, event_type, filename in sorted(planned, key=lambda item: item[0]):
            Attendance.objects.create(
                employee=emp,
                type=event_type,
                recorded_at=at,
                photo_path=filename,
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"ใส่ข้อมูลเดโมแล้ว: พนักงาน {len(created_employees)} คน (สมชาย ใจดี = boss), "
                f"บันทึกเวลา {len(planned)} รายการ, PIN {self.DEMO_PIN}"
            )
        )
