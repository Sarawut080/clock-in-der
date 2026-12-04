"""Attendance photo storage, summarization, and atomic clock-in/out service (BR1-BR5)."""
from __future__ import annotations

import datetime as dt
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from accounts.models import Employee
from attendance.models import Attendance
from core.exceptions import ServiceError
from core.utils import day_bounds

FULL_DAY_MINUTES = 480

TYPE_LABELS = {
    Attendance.EventType.IN: "เข้างาน",
    Attendance.EventType.OUT: "ออกงาน",
}


class PhotoStorage:
    """Validated selfie storage with magic-byte verification (BR1, NFR4)."""

    MAX_BYTES = 10 * 1024 * 1024  # 10 MB
    HEIC_BRANDS = {b"heic", b"heix", b"heim", b"heis", b"hevc", b"mif1", b"msf1"}

    def __init__(self, upload_dir: Path | None = None) -> None:
        default_dir = getattr(settings, "UPLOAD_DIR", settings.MEDIA_ROOT)
        self._upload_dir = Path(upload_dir) if upload_dir is not None else Path(default_dir)

    @property
    def upload_dir(self) -> Path:
        return self._upload_dir

    @classmethod
    def detect_extension(cls, content: bytes) -> str | None:
        """Detect image type strictly from magic bytes (never trust filename/MIME)."""
        if content.startswith(b"\xff\xd8\xff"):
            return ".jpg"
        if content.startswith(b"\x89PNG\r\n\x1a\n"):
            return ".png"
        if content[:4] == b"RIFF" and content[8:12] == b"WEBP":
            return ".webp"
        if content[4:8] == b"ftyp" and content[8:12] in cls.HEIC_BRANDS:
            return ".heic"
        return None

    def save(self, employee_id: int, content: bytes) -> str:
        if not content:
            raise ServiceError("PHOTO_REQUIRED")
        if len(content) > self.MAX_BYTES:
            raise ServiceError("PHOTO_TOO_LARGE")
        ext = self.detect_extension(content)
        if ext is None:
            raise ServiceError("INVALID_PHOTO")
        self._upload_dir.mkdir(parents=True, exist_ok=True)
        filename = f"{employee_id}_{uuid.uuid4().hex[:12]}{ext}"
        (self._upload_dir / filename).write_bytes(content)
        return filename

    def resolve_path(self, filename: str) -> Path:
        return self._upload_dir / Path(filename).name

    def exists(self, filename: str) -> bool:
        return self.resolve_path(filename).is_file()

    def delete(self, filename: str) -> None:
        self.resolve_path(filename).unlink(missing_ok=True)


@dataclass(frozen=True)
class DaySummary:
    first_in: str | None
    last_out: str | None
    worked_minutes: int
    is_complete: bool
    status: str
    open_since: dt.datetime | None


class AttendanceSummarizer:
    """Pair in->out events chronologically and compute status (D2, D4)."""

    @staticmethod
    def summarize(events: list[Attendance]) -> DaySummary:
        ordered = sorted(events, key=lambda e: (e.recorded_at, e.id or 0))
        worked = 0
        open_in: dt.datetime | None = None
        ins: list[dt.datetime] = []
        outs: list[dt.datetime] = []

        for ev in ordered:
            local_dt = timezone.localtime(ev.recorded_at)
            if ev.type == Attendance.EventType.IN:
                ins.append(local_dt)
                open_in = local_dt
            else:
                outs.append(local_dt)
                if open_in is not None:
                    worked += max(0, int((local_dt - open_in).total_seconds() // 60))
                    open_in = None

        incomplete = open_in is not None
        if incomplete:
            status = "INCOMPLETE"
        elif worked >= FULL_DAY_MINUTES:
            status = "OK"
        else:
            status = "SHORT"

        return DaySummary(
            first_in=ins[0].strftime("%H:%M") if ins else None,
            last_out=outs[-1].strftime("%H:%M") if outs and not incomplete else None,
            worked_minutes=worked,
            is_complete=not incomplete,
            status=status,
            open_since=open_in,
        )


class ClockService:
    """Atomic clock-in/out workflow with row-level locking (BR1-BR5)."""

    def __init__(self, photos: PhotoStorage | None = None) -> None:
        self.photos = photos or PhotoStorage()

    @staticmethod
    def ensure_can_clock(type_: str, last_type: str | None) -> None:
        """Enforce BR3: 1 round per day (in -> out -> done)."""
        if last_type == Attendance.EventType.OUT:
            raise ServiceError("DAY_COMPLETE")
        if type_ == Attendance.EventType.IN and last_type == Attendance.EventType.IN:
            raise ServiceError("ALREADY_CLOCKED_IN")
        if type_ == Attendance.EventType.OUT and last_type != Attendance.EventType.IN:
            raise ServiceError("NOT_CLOCKED_IN")

    def clock(
        self,
        employee_id: int,
        type_: str,
        content: bytes,
        now: dt.datetime | None = None,
    ) -> Attendance:
        if type_ not in (Attendance.EventType.IN, Attendance.EventType.OUT):
            raise ServiceError("BAD_REQUEST", "type ต้องเป็น in หรือ out")
        if not content:
            raise ServiceError("PHOTO_REQUIRED")

        filename = self.photos.save(employee_id, content)
        try:
            return self._record_atomic(employee_id, type_, filename, now)
        except BaseException:
            self.photos.delete(filename)
            raise

    @transaction.atomic
    def _record_atomic(
        self,
        employee_id: int,
        type_: str,
        filename: str,
        now: dt.datetime | None = None,
    ) -> Attendance:
        emp = (
            Employee.objects.select_for_update()
            .filter(pk=employee_id, is_active=True)
            .first()
        )
        if emp is None:
            raise ServiceError("EMPLOYEE_NOT_FOUND")

        # Single server timestamp fixes midnight boundary race condition (BR2)
        recorded_at = (
            timezone.localtime(now).replace(microsecond=0)
            if now
            else timezone.localtime().replace(microsecond=0)
        )
        start, end = day_bounds(recorded_at.date())
        last = (
            Attendance.objects.filter(
                employee=emp,
                recorded_at__gte=start,
                recorded_at__lt=end,
            )
            .order_by("-recorded_at", "-id")
            .first()
        )
        self.ensure_can_clock(type_, last.type if last else None)
        return Attendance.objects.create(
            employee=emp,
            type=type_,
            recorded_at=recorded_at,
            photo_path=filename,
        )

    def me_today(
        self,
        employee: Employee,
        now: dt.datetime | None = None,
    ) -> dict[str, Any]:
        current = (
            timezone.localtime(now).replace(microsecond=0)
            if now
            else timezone.localtime().replace(microsecond=0)
        )
        start, end = day_bounds(current.date())
        events = list(
            Attendance.objects.filter(
                employee=employee,
                recorded_at__gte=start,
                recorded_at__lt=end,
            ).order_by("recorded_at", "id")
        )
        summary = AttendanceSummarizer.summarize(events)
        live_minutes = summary.worked_minutes
        if summary.open_since is not None:
            live_minutes += max(0, int((current - summary.open_since).total_seconds() // 60))

        last_type = events[-1].type if events else None
        if last_type is None:
            next_action: str | None = Attendance.EventType.IN
        elif last_type == Attendance.EventType.IN:
            next_action = Attendance.EventType.OUT
        else:
            next_action = None

        serialized_events = []
        for ev in events:
            local_dt = timezone.localtime(ev.recorded_at)
            serialized_events.append(
                {
                    "id": ev.id,
                    "type": ev.type,
                    "type_label": TYPE_LABELS.get(ev.type, ev.type),
                    "recorded_at": local_dt.isoformat(timespec="seconds"),
                    "time_label": f"{local_dt:%H:%M} น.",
                    "photo_path": ev.photo_path,
                }
            )

        return {
            "employee_id": employee.id,
            "name": employee.name,
            "last_type": last_type,
            "next_action": next_action,
            "worked_minutes": summary.worked_minutes,
            "is_complete": summary.is_complete,
            "live_minutes": live_minutes,
            "open_since": summary.open_since.isoformat(timespec="seconds") if summary.open_since else None,
            "server_now": current.isoformat(timespec="seconds"),
            "events": serialized_events,
        }
