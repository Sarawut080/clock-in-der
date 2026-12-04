"""Playwright E2E tests for Worker flow, Boss dashboard, RBAC UI, and responsive layout."""
from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect

from tests.conftest import DEMO_PIN
from tests.helpers import tiny_png


def _attach_error_collectors(page: Page) -> list[str]:
    errors: list[str] = []
    page.on("pageerror", lambda exc: errors.append(f"pageerror: {exc}"))
    page.on(
        "console",
        lambda msg: errors.append(f"console.{msg.type}: {msg.text}")
        if msg.type == "error"
        else None,
    )
    return errors


def _login(page: Page, live_url: str, name: str, pin: str = DEMO_PIN) -> None:
    page.goto(f"{live_url}/login/", wait_until="networkidle")
    page.locator("#employee").select_option(label=name)
    page.locator("#pin").fill(pin)
    page.locator("#submit").click()
    page.wait_for_url(f"{live_url}/")


@pytest.mark.e2e
def test_worker_flow_clock_in_out_and_logout(page: Page, live_url: str):
    errors = _attach_error_collectors(page)

    _login(page, live_url, "สมหญิง รักงาน")

    # Worker sees /boss/ dashboard link per original use case
    expect(page.locator('a[href="/boss/"]')).to_be_visible()
    expect(page.locator("#employee-name")).to_have_text("สมหญิง รักงาน")
    expect(page.locator("#tape .tape-cell")).to_have_count(8)

    png_file = {"name": "selfie.png", "mimeType": "image/png", "buffer": tiny_png(16, 16)}

    # Clock IN
    expect(page.locator("#clock-btn")).to_contain_text("บันทึกเข้างาน")
    page.locator("#clock-btn").click()
    expect(page.locator("#clock-form")).to_be_visible()
    expect(page.locator("#confirm-btn")).to_be_disabled()

    page.locator("#photo").set_input_files(png_file)
    expect(page.locator("#preview")).to_be_visible()
    expect(page.locator("#confirm-btn")).to_be_enabled()
    page.locator("#confirm-btn").click()

    expect(page.locator("#done")).to_be_visible()
    expect(page.locator("#done-label")).to_contain_text("บันทึกเข้างานแล้ว")
    page.locator("#done-btn").click()

    # Live hours state after clock-in
    expect(page.locator("#log")).to_contain_text("เข้างาน")
    expect(page.locator("#hours-note")).to_contain_text("เข้างานเมื่อ")
    expect(page.locator("#tape .tape-cell")).to_have_count(8)

    # Clock OUT
    expect(page.locator("#clock-btn")).to_contain_text("บันทึกออกงาน")
    page.locator("#clock-btn").click()
    page.locator("#photo").set_input_files(png_file)
    expect(page.locator("#confirm-btn")).to_be_enabled()
    page.locator("#confirm-btn").click()

    expect(page.locator("#done")).to_be_visible()
    expect(page.locator("#done-label")).to_contain_text("บันทึกออกงานแล้ว")
    page.locator("#done-btn").click()

    # Day complete state
    expect(page.locator("#day-complete")).to_be_visible()
    expect(page.locator("#clock-btn")).to_be_hidden()

    # Logout
    page.locator("#logout-btn").click()
    page.wait_for_url(f"{live_url}/login/")

    assert errors == [], f"Unexpected browser errors: {errors}"


@pytest.mark.e2e
def test_worker_can_open_dashboard_via_link(page: Page, live_url: str):
    errors = _attach_error_collectors(page)

    _login(page, live_url, "วิชัย ตั้งใจ")
    boss_link = page.locator('a[href="/boss/"]')
    expect(boss_link).to_be_visible()
    boss_link.click()
    page.wait_for_url(f"{live_url}/boss/")
    expect(page.locator("#counts .kpi")).to_have_count(3)
    assert errors == []


@pytest.mark.e2e
def test_boss_dashboard_filters_kpis_accordion_and_responsive(page: Page, live_url: str):
    errors = _attach_error_collectors(page)

    _login(page, live_url, "สมชาย ใจดี")

    # Boss sees link to /boss/ on worker page
    boss_link = page.locator('a[href="/boss/"]')
    expect(boss_link).to_be_visible()
    boss_link.click()
    page.wait_for_url(f"{live_url}/boss/")

    # 3 KPI cards visible
    expect(page.locator("#counts .kpi")).to_have_count(3)
    expect(page.locator("#counts .kpi-ok")).to_be_visible()
    expect(page.locator("#counts .kpi-short")).to_be_visible()
    expect(page.locator("#counts .kpi-incomplete")).to_be_visible()

    # Switch period filter to 'week' (7 days) to guarantee rows with photos
    with page.expect_navigation(wait_until="networkidle"):
        page.locator("#period").select_option("week")

    person_rows = page.locator("tr.person")
    assert person_rows.count() > 0

    # Expand and collapse photo accordion
    first_btn = page.locator(".photos-btn").first
    detail_id = first_btn.get_attribute("aria-controls")
    assert detail_id is not None
    detail_row = page.locator(f"#{detail_id}")

    expect(first_btn).to_have_attribute("aria-expanded", "false")
    expect(detail_row).to_be_hidden()

    first_btn.click()
    expect(first_btn).to_have_attribute("aria-expanded", "true")
    expect(detail_row).to_be_visible()

    first_btn.click()
    expect(first_btn).to_have_attribute("aria-expanded", "false")
    expect(detail_row).to_be_hidden()

    # Responsive layout check: 320px, 375px, 1280px — zero horizontal scroll
    for width, height in ((320, 640), (375, 812), (1280, 800)):
        page.set_viewport_size({"width": width, "height": height})
        overflow = page.evaluate(
            "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
        )
        assert overflow <= 0, f"Horizontal overflow of {overflow}px at {width}x{height}"

    assert errors == [], f"Unexpected browser errors: {errors}"
