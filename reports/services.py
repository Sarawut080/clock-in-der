"""Boss dashboard attendance reporting service (UC5, UC6)."""
from __future__ import annotations

import datetime as dt
from typing import Any

from django.utils import timezone

from accounts.models import Employee
from attendance.models import Attendance
from attendance.services import TYPE_LABELS, AttendanceSummarizer, PhotoStorage
from core.exceptions import ServiceError
from core.utils import day_bounds, format_thai_date, format_worked_minutes

MAX_REPORT_DAYS = 365

STATUS_ORDER = {"INCOMPLETE": 0, "SHORT": 1, "OK": 2}
STATUS_LABELS = {
    "INCOMPLETE": "ยังไม่ครบ",
    "SHORT": "ไม่ครบ 8 ชม.",
    "OK": "ครบ",
}


class ReportService:
    """Single-query attendance report builder with attention-first sorting and KPI counts."""

    def __init__(self, photos: PhotoStorage | None = None) -> None:
        self.photos = photos or PhotoStorage()

    def build_report(
        self,
        start: dt.date,
        end: dt.date,
        employee_id: int | None = None,
    ) -> dict[str, Any]:
        if end < start:
            raise ServiceError("BAD_REQUEST", "วันที่เริ่มต้องไม่หลังวันที่สิ้นสุด")
        if (end - start).days > MAX_REPORT_DAYS:
            raise ServiceError("BAD_REQUEST", "เลือกช่วงวันที่ไม่เกิน 1 ปี")

        lower, _ = day_bounds(start)
        _, upper = day_bounds(end)

        qs = Attendance.objects.select_related("employee").filter(
            recorded_at__gte=lower,
            recorded_at__lt=upper,
        )
        if employee_id is not None:
            qs = qs.filter(employee_id=employee_id)
        events = list(qs.order_by("recorded_at", "id"))

        grouped: dict[tuple[dt.date, int], tuple[Employee, list[Attendance]]] = {}
        for ev in events:
            local_day = timezone.localtime(ev.recorded_at).date()
            key = (local_day, ev.employee_id)
            if key not in grouped:
                grouped[key] = (ev.employee, [])
            grouped[key][1].append(ev)

        rows: list[dict[str, Any]] = []
        kpi = {"ok": 0, "short": 0, "incomplete": 0}

        for (day, _emp_id), (emp, day_events) in grouped.items():
            summary = AttendanceSummarizer.summarize(day_events)
            kpi[summary.status.lower()] += 1
            event_items = []
            for ev in day_events:
                local_dt = timezone.localtime(ev.recorded_at)
                event_items.append(
                    {
                        "id": ev.id,
                        "type": ev.type,
                        "type_label": TYPE_LABELS.get(ev.type, ev.type),
                        "recorded_at": local_dt.isoformat(timespec="seconds"),
                        "time_label": f"{local_dt:%H:%M} น.",
                        "photo_path": ev.photo_path,
                        "photo_missing": not self.photos.exists(ev.photo_path),
                    }
                )
            rows.append(
                {
                    "date_iso": day.isoformat(),
                    "date_label": format_thai_date(day),
                    "employee_id": emp.id,
                    "name": emp.name,
                    "first_in": summary.first_in,
                    "first_in_label": f"{summary.first_in} น." if summary.first_in else None,
                    "last_out": summary.last_out,
                    "last_out_label": f"{summary.last_out} น." if summary.last_out else None,
                    "worked_minutes": summary.worked_minutes,
                    "worked_label": format_worked_minutes(summary.worked_minutes),
                    "status": summary.status,
                    "status_label": STATUS_LABELS[summary.status],
                    "events": event_items,
                }
            )

        # Attention-first sort: INCOMPLETE -> SHORT -> OK, then Thai name, then date
        rows.sort(key=lambda r: (STATUS_ORDER[r["status"]], r["name"], r["date_iso"]))

        return {
            "rows": rows,
            "kpi": kpi,
        }
