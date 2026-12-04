"""Unit tests for PinHasher, clean_name, normalize_name, and AuthThrottle."""
from __future__ import annotations

import pytest
from django.core.cache.backends.locmem import LocMemCache

from accounts.services import AuthThrottle, PinHasher, clean_name, normalize_name


# ---------- PinHasher ----------


class TestPinHasher:
    def test_hash_is_salted_and_verifies_valid_pin(self):
        hasher = PinHasher()
        h1 = hasher.hash("123456")
        h2 = hasher.hash("123456")
        assert h1 != h2
        assert "$" in h1
        assert hasher.verify("123456", h1) is True
        assert hasher.verify("123456", h2) is True

    def test_rejects_wrong_pin(self):
        hasher = PinHasher()
        stored = hasher.hash("123456")
        assert hasher.verify("000000", stored) is False
        assert hasher.verify("123457", stored) is False

    @pytest.mark.parametrize(
        "malformed",
        [
            None,
            "",
            "no-dollar-sign",
            "a$b$c",
            "not-hex$deadbeef",
            "$deadbeef",
            "deadbeef$",
        ],
    )
    def test_malformed_hash_returns_false_without_raising(self, malformed):
        hasher = PinHasher()
        assert hasher.verify("123456", malformed) is False


# ---------- clean_name & normalize_name ----------


class TestNameNormalization:
    @pytest.mark.parametrize(
        "raw,expected",
        [
            ("  สมชาย   ใจดี  ", "สมชาย ใจดี"),
            ("\u200bสมหญิง\t\nรักงาน\r", "สมหญิง รักงาน"),
            ("\x00\x07วิชัย\x1f ตั้งใจ", "วิชัย ตั้งใจ"),
            ("", ""),
            ("   \t\n  ", ""),
            (None, ""),
        ],
    )
    def test_clean_name_strips_control_chars_and_collapses_spaces(self, raw, expected):
        assert clean_name(raw) == expected

    def test_normalize_name_casefolds_and_collapses_spaces(self):
        assert normalize_name("  Somchai   Jaidee ") == "somchai jaidee"
        assert normalize_name("SOMCHAI JAIDEE") == normalize_name("somchai   jaidee")


# ---------- AuthThrottle ----------


class FakeTimer:
    def __init__(self, start: float = 1_000_000.0) -> None:
        self.t = start

    def __call__(self) -> float:
        return self.t

    def advance(self, seconds: float) -> None:
        self.t += seconds


def _make_throttle(timer: FakeTimer) -> AuthThrottle:
    cache = LocMemCache("unit-throttle", {"OPTIONS": {"MAX_ENTRIES": 1000}})
    cache.clear()
    return AuthThrottle(cache_backend=cache, now=timer)


class TestAuthThrottle:
    def test_employee_locks_on_5th_failure_and_unlocks_after_5_minutes(self):
        timer = FakeTimer()
        throttle = _make_throttle(timer)

        for i in range(4):
            locked = throttle.record_employee_failure(employee_id=1)
            assert locked is False, f"Attempt {i + 1} should not lock"
            assert throttle.is_employee_locked(1) is False

        assert throttle.record_employee_failure(employee_id=1) is True
        assert throttle.is_employee_locked(1) is True
        # Other employees are unaffected
        assert throttle.is_employee_locked(2) is False

        # Still locked at 4m59s
        timer.advance(AuthThrottle.EMP_LOCK_SECONDS - 1)
        assert throttle.is_employee_locked(1) is True

        # Unlocked at 5m00s
        timer.advance(1)
        assert throttle.is_employee_locked(1) is False

    def test_employee_reset_clears_failure_counter_and_lock(self):
        timer = FakeTimer()
        throttle = _make_throttle(timer)

        for _ in range(5):
            throttle.record_employee_failure(10)
        assert throttle.is_employee_locked(10) is True

        throttle.reset_employee(10)
        assert throttle.is_employee_locked(10) is False
        # Next single failure should not immediately re-lock
        assert throttle.record_employee_failure(10) is False

    def test_ip_login_blocks_at_exact_20th_failure_and_expires_after_window(self):
        timer = FakeTimer()
        throttle = _make_throttle(timer)
        ip = "192.168.1.50"

        for i in range(19):
            blocked = throttle.record_ip_login_failure(ip)
            assert blocked is False, f"Failure {i + 1} should not block"
            assert throttle.is_ip_login_blocked(ip) is False

        assert throttle.record_ip_login_failure(ip) is True
        assert throttle.is_ip_login_blocked(ip) is True
        assert throttle.is_ip_login_blocked("192.168.1.51") is False

        # After 10-minute sliding window, hits expire
        timer.advance(AuthThrottle.IP_WINDOW_SECONDS + 1)
        assert throttle.is_ip_login_blocked(ip) is False

    def test_ip_registration_blocks_at_exact_5th_registration(self):
        timer = FakeTimer()
        throttle = _make_throttle(timer)
        ip = "10.0.0.7"

        for i in range(4):
            throttle.record_ip_registration(ip)
            assert throttle.is_ip_register_blocked(ip) is False, f"Reg {i + 1} should not block"

        throttle.record_ip_registration(ip)
        assert throttle.is_ip_register_blocked(ip) is True
        assert throttle.is_ip_register_blocked("10.0.0.8") is False

        timer.advance(AuthThrottle.IP_WINDOW_SECONDS + 1)
        assert throttle.is_ip_register_blocked(ip) is False
