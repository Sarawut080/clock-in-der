"""Unit tests for AttendanceSummarizer (D2, D4: 480m=OK, 479m=SHORT, open=INCOMPLETE, floor)."""
from __future__ import annotations

import datetime as dt

from attendance.models import Attendance
from attendance.services import AttendanceSummarizer
from tests.helpers import BKK


def _ev(ev_type: str, hour: int, minute: int, second: int = 0, eid: int = 1) -> Attendance:
    return Attendance(
        id=eid,
        type=ev_type,
        recorded_at=dt.datetime(2026, 10, 25, hour, minute, second, tzinfo=BKK),
        photo_path="dummy.jpg",
    )


class TestAttendanceSummarizer:
    def test_480_minutes_is_ok(self):
        events = [
            _ev(Attendance.EventType.IN, 8, 0, 0, eid=1),
            _ev(Attendance.EventType.OUT, 16, 0, 0, eid=2),
        ]
        summary = AttendanceSummarizer.summarize(events)
        assert summary.worked_minutes == 480
        assert summary.status == "OK"
        assert summary.is_complete is True
        assert summary.first_in == "08:00"
        assert summary.last_out == "16:00"
        assert summary.open_since is None

    def test_479_minutes_is_short(self):
        events = [
            _ev(Attendance.EventType.IN, 8, 0, 0, eid=1),
            _ev(Attendance.EventType.OUT, 15, 59, 59, eid=2),  # 479m 59s -> floor to 479m
        ]
        summary = AttendanceSummarizer.summarize(events)
        assert summary.worked_minutes == 479
        assert summary.status == "SHORT"
        assert summary.is_complete is True
        assert summary.first_in == "08:00"
        assert summary.last_out == "15:59"

    def test_open_in_without_out_is_incomplete(self):
        in_ev = _ev(Attendance.EventType.IN, 8, 15, 0, eid=1)
        summary = AttendanceSummarizer.summarize([in_ev])
        assert summary.worked_minutes == 0
        assert summary.status == "INCOMPLETE"
        assert summary.is_complete is False
        assert summary.first_in == "08:15"
        assert summary.last_out is None
        assert summary.open_since == in_ev.recorded_at

    def test_floors_partial_minutes(self):
        events = [
            _ev(Attendance.EventType.IN, 9, 0, 0, eid=1),
            _ev(Attendance.EventType.OUT, 9, 10, 59, eid=2),  # 10m 59s -> 10m
        ]
        summary = AttendanceSummarizer.summarize(events)
        assert summary.worked_minutes == 10
        assert summary.status == "SHORT"

    def test_sorts_unordered_events_before_pairing(self):
        events = [
            _ev(Attendance.EventType.OUT, 17, 0, 0, eid=2),
            _ev(Attendance.EventType.IN, 8, 0, 0, eid=1),
        ]
        summary = AttendanceSummarizer.summarize(events)
        assert summary.worked_minutes == 540
        assert summary.status == "OK"
        assert summary.first_in == "08:00"
        assert summary.last_out == "17:00"

    def test_empty_events(self):
        summary = AttendanceSummarizer.summarize([])
        assert summary.worked_minutes == 0
        assert summary.status == "SHORT"
        assert summary.is_complete is True
        assert summary.first_in is None
        assert summary.last_out is None
        assert summary.open_since is None
