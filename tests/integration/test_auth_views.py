"""Integration tests for authentication views, CSRF, lockout, and redirects."""
from __future__ import annotations

import pytest
from django.test import Client
from django.urls import reverse

from accounts.models import Employee


@pytest.mark.django_db
class TestAuthViews:
    def test_anonymous_redirects_and_json_401(self, client: Client):
        assert client.get(reverse("worker")).status_code == 302
        assert client.get(reverse("worker")).url == reverse("login")

        assert client.get(reverse("boss")).status_code == 302
        assert client.get(reverse("boss")).url == reverse("login")

        resp = client.get(reverse("me_today"), HTTP_ACCEPT="application/json")
        assert resp.status_code == 401
        assert resp.json()["error"] == "UNAUTHENTICATED"

    def test_login_logout_and_authenticated_redirect(self, client: Client, make_employee):
        emp = make_employee(name="สมหญิง รักงาน", pin="246810")

        # GET /login/
        res = client.get(reverse("login"))
        assert res.status_code == 200
        assert "สมหญิง รักงาน" in res.content.decode("utf-8")

        # Valid POST /login/
        res = client.post(reverse("login"), {"employee_id": emp.id, "pin": "246810"})
        assert res.status_code == 302
        assert res.url == reverse("worker")

        # Authenticated user visiting /login/ or /register/ redirects to /
        assert client.get(reverse("login")).status_code == 302
        assert client.get(reverse("register")).status_code == 302

        # GET /logout/ is method not allowed (POST only)
        assert client.get(reverse("logout")).status_code == 405

        # POST /logout/ clears session and redirects to /login/
        res = client.post(reverse("logout"))
        assert res.status_code == 302
        assert res.url == reverse("login")
        assert client.get(reverse("worker")).status_code == 302

    def test_login_lockout_after_5_wrong_pins(self, client: Client, make_employee):
        emp = make_employee(name="วิชัย ตั้งใจ", pin="123456")

        for attempt in range(4):
            res = client.post(reverse("login"), {"employee_id": emp.id, "pin": "000000"})
            assert res.status_code == 200, f"Attempt {attempt + 1}"
            html = res.content.decode("utf-8")
            assert "PIN ไม่ถูกต้อง" in html

        # 5th failed attempt triggers lockout
        res = client.post(reverse("login"), {"employee_id": emp.id, "pin": "000000"})
        assert res.status_code == 200
        assert "ลองใหม่ได้ในอีก 5 นาที" in res.content.decode("utf-8")

        # Even correct PIN is rejected while locked
        res_valid = client.post(reverse("login"), {"employee_id": emp.id, "pin": "123456"})
        assert res_valid.status_code == 200
        assert "ลองใหม่ได้ในอีก 5 นาที" in res_valid.content.decode("utf-8")

    def test_inactive_employee_cannot_login(self, client: Client, make_employee):
        inactive = make_employee(name="ปรีชา ลาออกแล้ว", pin="123456", is_active=False)
        res = client.post(reverse("login"), {"employee_id": inactive.id, "pin": "123456"})
        assert res.status_code == 200
        assert "ไม่พบชื่อนี้ในรายชื่อพนักงาน" in res.content.decode("utf-8")

    def test_register_creates_worker_and_rejects_duplicate_and_mismatch(self, client: Client):
        # PIN mismatch
        res = client.post(
            reverse("register"),
            {"name": "มานี มีสุข", "pin": "111222", "pin_confirm": "111223"},
        )
        assert res.status_code == 200
        assert "PIN 2 ช่องไม่ตรงกัน" in res.content.decode("utf-8")
        assert Employee.objects.count() == 0

        # Valid registration auto-logs in
        res = client.post(
            reverse("register"),
            {"name": "  มานี   มีสุข  ", "pin": "111222", "pin_confirm": "111222"},
        )
        assert res.status_code == 302
        assert res.url == reverse("worker")
        emp = Employee.objects.get(name="มานี มีสุข")
        assert emp.role == Employee.Role.WORKER

        # Logout and attempt duplicate with extra whitespace
        client.post(reverse("logout"))
        res_dup = client.post(
            reverse("register"),
            {"name": "มานี  มีสุข", "pin": "222333", "pin_confirm": "222333"},
        )
        assert res_dup.status_code == 200
        assert "ชื่อนี้ลงทะเบียนแล้ว" in res_dup.content.decode("utf-8")

    def test_csrf_protection_enforced_on_post(self, make_employee):
        emp = make_employee(name="ทดสอบ ซีเอสอาร์เอฟ", pin="123456")
        csrf_client = Client(enforce_csrf_checks=True)
        res = csrf_client.post(reverse("login"), {"employee_id": emp.id, "pin": "123456"})
        assert res.status_code == 403
