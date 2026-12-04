"""Integration tests for clock-in/out state machine, photo validation, and cleanup."""
from __future__ import annotations

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.urls import reverse

from attendance.models import Attendance
from attendance.services import PhotoStorage
from tests.helpers import JPEG, tiny_png


def _login(client: Client, employee_id: int, pin: str = "123456") -> None:
    res = client.post(reverse("login"), {"employee_id": employee_id, "pin": pin})
    assert res.status_code == 302


@pytest.mark.django_db
class TestClockViews:
    def test_full_day_state_machine_and_invalid_transitions(self, client: Client, make_employee, settings):
        emp = make_employee(name="สมหญิง รักงาน", pin="123456")
        _login(client, emp.id)

        # Initial /me/today/ -> None -> next_action='in'
        today = client.get(reverse("me_today"), HTTP_ACCEPT="application/json")
        assert today.status_code == 200
        body = today.json()
        assert body["last_type"] is None
        assert body["next_action"] == "in"
        assert body["worked_minutes"] == 0
        assert body["events"] == []

        # Out before in -> 409 NOT_CLOCKED_IN, and uploaded photo is cleaned up
        r_bad_out = client.post(
            reverse("clock"),
            {"type": "out", "photo": SimpleUploadedFile("s.png", tiny_png(), content_type="image/png")},
            HTTP_ACCEPT="application/json",
        )
        assert r_bad_out.status_code == 409
        assert r_bad_out.json()["error"] == "NOT_CLOCKED_IN"
        upload_dir = settings.UPLOAD_DIR
        assert not upload_dir.exists() or list(upload_dir.glob("*")) == []

        # Clock in -> 200
        r_in = client.post(
            reverse("clock"),
            {"type": "in", "photo": SimpleUploadedFile("in.png", tiny_png(), content_type="image/png")},
            HTTP_ACCEPT="application/json",
        )
        assert r_in.status_code == 200
        assert r_in.json()["ok"] is True
        assert r_in.json()["type"] == "in"
        files_after_in = list(upload_dir.glob("*"))
        assert len(files_after_in) == 1

        # Double clock in -> 409 ALREADY_CLOCKED_IN, no extra file left behind
        r_dup_in = client.post(
            reverse("clock"),
            {"type": "in", "photo": SimpleUploadedFile("in2.jpg", JPEG, content_type="image/jpeg")},
            HTTP_ACCEPT="application/json",
        )
        assert r_dup_in.status_code == 409
        assert r_dup_in.json()["error"] == "ALREADY_CLOCKED_IN"
        assert len(list(upload_dir.glob("*"))) == 1

        # /me/today/ now has open_since and next_action='out'
        mid = client.get(reverse("me_today"), HTTP_ACCEPT="application/json").json()
        assert mid["last_type"] == "in"
        assert mid["next_action"] == "out"
        assert mid["open_since"] is not None
        assert len(mid["events"]) == 1

        # Clock out -> 200
        r_out = client.post(
            reverse("clock"),
            {"type": "out", "photo": SimpleUploadedFile("out.jpg", JPEG, content_type="image/jpeg")},
            HTTP_ACCEPT="application/json",
        )
        assert r_out.status_code == 200
        assert r_out.json()["type"] == "out"
        assert len(list(upload_dir.glob("*"))) == 2

        # Further clock in or out -> 409 DAY_COMPLETE, no extra file left behind
        for ev_type in ("in", "out"):
            r_done = client.post(
                reverse("clock"),
                {"type": ev_type, "photo": SimpleUploadedFile("x.jpg", JPEG, content_type="image/jpeg")},
                HTTP_ACCEPT="application/json",
            )
            assert r_done.status_code == 409
            assert r_done.json()["error"] == "DAY_COMPLETE"
        assert len(list(upload_dir.glob("*"))) == 2

        end = client.get(reverse("me_today"), HTTP_ACCEPT="application/json").json()
        assert end["last_type"] == "out"
        assert end["next_action"] is None
        assert len(end["events"]) == 2
        assert Attendance.objects.filter(employee=emp).count() == 2

    def test_rejects_missing_or_invalid_photo(self, client: Client, make_employee):
        emp = make_employee(name="มานี มีสุข", pin="123456")
        _login(client, emp.id)

        r_missing = client.post(
            reverse("clock"),
            {"type": "in"},
            HTTP_ACCEPT="application/json",
        )
        assert r_missing.status_code == 400
        assert r_missing.json()["error"] == "PHOTO_REQUIRED"

        r_svg = client.post(
            reverse("clock"),
            {
                "type": "in",
                "photo": SimpleUploadedFile("x.svg", b"<svg></svg>", content_type="image/svg+xml"),
            },
            HTTP_ACCEPT="application/json",
        )
        assert r_svg.status_code == 400
        assert r_svg.json()["error"] == "INVALID_PHOTO"

    def test_html_form_fallback_redirects_to_worker(self, client: Client, make_employee):
        emp = make_employee(name="วิชัย ตั้งใจ", pin="123456")
        _login(client, emp.id)

        r = client.post(
            reverse("clock"),
            {"type": "in", "photo": SimpleUploadedFile("in.png", tiny_png(), content_type="image/png")},
        )
        assert r.status_code == 302
        assert r.url == reverse("worker")
        assert Attendance.objects.filter(employee=emp, type="in").count() == 1
