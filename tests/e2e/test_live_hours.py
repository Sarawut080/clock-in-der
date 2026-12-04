"""Playwright E2E tests for the 8-cell .tape live hours indicator."""
from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect

from tests.conftest import DEMO_PIN
from tests.helpers import tiny_png


@pytest.mark.e2e
def test_tape_live_hours_renders_8_cells_and_live_aria_label(page: Page, live_url: str):
    errors: list[str] = []
    page.on("pageerror", lambda exc: errors.append(f"pageerror: {exc}"))
    page.on(
        "console",
        lambda msg: errors.append(f"console.{msg.type}: {msg.text}")
        if msg.type == "error"
        else None,
    )

    page.goto(f"{live_url}/login/", wait_until="networkidle")
    page.locator("#employee").select_option(label="มานี มีสุข")
    page.locator("#pin").fill(DEMO_PIN)
    page.locator("#submit").click()
    page.wait_for_url(f"{live_url}/")

    # Initially 8 empty cells, 0 ชม. 0 นาที
    tape = page.locator("#tape")
    expect(tape.locator(".tape-cell")).to_have_count(8)
    expect(page.locator("#hours")).to_contain_text("0ชม.0นาที")

    # Clock in with PNG photo -> live running state
    page.locator("#clock-btn").click()
    page.locator("#photo").set_input_files(
        {"name": "in.png", "mimeType": "image/png", "buffer": tiny_png(16, 16)}
    )
    page.locator("#confirm-btn").click()
    expect(page.locator("#done")).to_be_visible()
    page.locator("#done-btn").click()

    expect(tape.locator(".tape-cell")).to_have_count(8)
    aria = tape.get_attribute("aria-label") or ""
    assert "กำลังนับ" in aria
    assert "8 ชั่วโมง" in aria
    expect(page.locator("#hours-note")).to_contain_text("เข้างานเมื่อ")

    assert errors == [], f"Unexpected browser errors: {errors}"
