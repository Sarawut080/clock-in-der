"""Shared Bangkok timezone and Thai date/time formatting utilities (NFR6)."""
from __future__ import annotations

import datetime as dt
from zoneinfo import ZoneInfo

from django.http import HttpRequest
from django.utils import timezone

BKK = ZoneInfo("Asia/Bangkok")

THAI_MONTHS_SHORT = (
    "",
    "ม.ค.",
    "ก.พ.",
    "มี.ค.",
    "เม.ย.",
    "พ.ค.",
    "มิ.ย.",
    "ก.ค.",
    "ส.ค.",
    "ก.ย.",
    "ต.ค.",
    "พ.ย.",
    "ธ.ค.",
)


def format_thai_date(day: dt.date) -> str:
    """Format a date as Thai Buddhist Era short label (e.g. '4 ธ.ค. 2569')."""
    return f"{day.day} {THAI_MONTHS_SHORT[day.month]} {day.year + 543}"


def format_worked_minutes(minutes: int) -> str:
    """Format total worked minutes as Thai hours/minutes string."""
    hours, mins = divmod(max(0, minutes), 60)
    if hours and mins:
        return f"{hours} ชม. {mins} นาที"
    if hours:
        return f"{hours} ชม."
    return f"{mins} นาที"


def day_bounds(day: dt.date) -> tuple[dt.datetime, dt.datetime]:
    """Return [00:00, next-day 00:00) in Asia/Bangkok for index-friendly range queries."""
    tz = timezone.get_current_timezone()
    start = dt.datetime.combine(day, dt.time.min, tzinfo=tz)
    return start, start + dt.timedelta(days=1)


def client_ip(request: HttpRequest) -> str:
    """Extract client IP address from request metadata."""
    return request.META.get("REMOTE_ADDR") or "unknown"


def wants_json(request: HttpRequest) -> bool:
    """Check whether the client expects a JSON response."""
    accept = request.headers.get("Accept", "")
    requested_with = request.headers.get("X-Requested-With", "")
    return (
        "application/json" in accept
        or requested_with.lower() == "xmlhttprequest"
        or request.path.startswith("/api/")
    )
