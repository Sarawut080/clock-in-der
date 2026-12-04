"""Integration tests for RBAC (/boss/, /photos/) and HTTP security headers."""
from __future__ import annotations

import pytest
from django.test import Client
from django.urls import reverse

from accounts.models import Employee
from attendance.services import ClockService
from tests.helpers import tiny_png


def _login(client: Client, employee_id: int, pin: str = "123456") -> None:
    res = client.post(reverse("login"), {"employee_id": employee_id, "pin": pin})
    assert res.status_code == 302


@pytest.mark.django_db
class TestRbacAndPhotos:
    def test_worker_can_access_dashboard_and_photos_per_original_use_case(
        self, client: Client, make_employee
    ):
        worker_a = make_employee(name="พนักงาน เอ", pin="123456", role=Employee.Role.WORKER)
        worker_b = make_employee(name="พนักงาน บี", pin="123456", role=Employee.Role.WORKER)

        ev_a = ClockService().clock(worker_a.id, "in", tiny_png())
        ev_b = ClockService().clock(worker_b.id, "in", tiny_png())

        # Anonymous users cannot access /boss/ or /photos/
        assert client.get(reverse("boss")).status_code == 302
        assert client.get(reverse("photo_serve", args=[ev_a.photo_path])).status_code == 302

        _login(client, worker_a.id)

        # Worker page shows link to /boss/
        worker_page = client.get(reverse("worker"))
        assert worker_page.status_code == 200
        assert reverse("boss") in worker_page.content.decode("utf-8")

        # Worker can access /boss/ dashboard
        boss_resp = client.get(reverse("boss"))
        assert boss_resp.status_code == 200

        # Worker can view own photo and dashboard photos
        own_photo = client.get(reverse("photo_serve", args=[ev_a.photo_path]))
        assert own_photo.status_code == 200
        assert own_photo.getvalue() == tiny_png()

        other_photo = client.get(reverse("photo_serve", args=[ev_b.photo_path]))
        assert other_photo.status_code == 200
        assert other_photo.getvalue() == tiny_png()

    def test_boss_can_access_dashboard_filters_and_all_photos(
        self, client: Client, make_employee
    ):
        boss = make_employee(name="สมชาย ใจดี", pin="123456", role=Employee.Role.BOSS)
        worker = make_employee(name="สมหญิง รักงาน", pin="123456", role=Employee.Role.WORKER)
        ev_worker = ClockService().clock(worker.id, "in", tiny_png())

        _login(client, boss.id)

        # Worker page shows /boss/ link for boss
        worker_page = client.get(reverse("worker"))
        assert worker_page.status_code == 200
        assert reverse("boss") in worker_page.content.decode("utf-8")

        # Boss dashboard works with default and period filters
        for query in ("", "?period=today", "?period=yesterday", "?period=week", "?period=month"):
            res = client.get(reverse("boss") + query)
            assert res.status_code == 200

        # Boss can view worker's photo with exact PNG bytes
        photo_resp = client.get(reverse("photo_serve", args=[ev_worker.photo_path]))
        assert photo_resp.status_code == 200
        assert photo_resp.getvalue() == tiny_png()

        # Nonexistent photo returns 404
        assert client.get(reverse("photo_serve", args=["does_not_exist.png"])).status_code == 404


@pytest.mark.django_db
class TestSecurityHeaders:
    def test_app_pages_have_strict_csp_nosniff_and_nostore(self, client: Client, make_employee):
        boss = make_employee(name="สมชาย ใจดี", pin="123456", role=Employee.Role.BOSS)

        # Unauthenticated app pages
        for url in (reverse("login"), reverse("register")):
            res = client.get(url)
            assert res.status_code == 200
            assert res["Cache-Control"] == "no-store"
            assert res["X-Content-Type-Options"] == "nosniff"
            assert res["Referrer-Policy"] == "same-origin"
            assert "Content-Security-Policy" in res
            assert "default-src 'self'" in res["Content-Security-Policy"]
            assert "frame-ancestors 'none'" in res["Content-Security-Policy"]

        # Authenticated app pages
        _login(client, boss.id)
        for url in (reverse("worker"), reverse("boss")):
            res = client.get(url)
            assert res.status_code == 200
            assert res["Cache-Control"] == "no-store"
            assert res["X-Content-Type-Options"] == "nosniff"
            assert "Content-Security-Policy" in res

    def test_django_admin_has_no_csp_header(self, client: Client):
        res = client.get("/admin/login/")
        assert res.status_code == 200
        assert "Content-Security-Policy" not in res
        assert res["X-Content-Type-Options"] == "nosniff"
        assert res["Cache-Control"] == "no-store"
