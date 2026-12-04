"""Authentication, PIN hashing, and rate-limiting services (BR6, BR8)."""
from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import time
from typing import Callable

from django.core.cache import BaseCache, cache as default_cache
from django.db import IntegrityError, transaction
from django.db.models import Func, TextField, Value
from django.db.models.functions import Lower, Trim

from accounts.models import Employee
from core.exceptions import ServiceError

PIN_PATTERN = re.compile(r"[0-9]{6}")


def clean_name(raw: str | None) -> str:
    """Strip non-printable/invisible control characters and collapse whitespace."""
    printable = "".join(ch for ch in (raw or "") if ch.isprintable() or ch.isspace())
    return " ".join(printable.split())


def normalize_name(name: str) -> str:
    """Canonical form matching PostgreSQL unique index idx_employees_name (BR8)."""
    return " ".join(name.split()).casefold()


class PinHasher:
    """PBKDF2-HMAC-SHA256 PIN hasher (200,000 rounds, BR6)."""

    ROUNDS = 200_000

    def hash(self, pin: str) -> str:
        salt = secrets.token_bytes(16)
        digest = hashlib.pbkdf2_hmac("sha256", pin.encode("utf-8"), salt, self.ROUNDS)
        return f"{salt.hex()}${digest.hex()}"

    def verify(self, pin: str, stored: str | None) -> bool:
        if not stored:
            return False
        parts = stored.split("$")
        if len(parts) != 2:
            return False
        salt_hex, digest_hex = parts
        try:
            salt = bytes.fromhex(salt_hex)
        except ValueError:
            return False
        digest = hashlib.pbkdf2_hmac("sha256", pin.encode("utf-8"), salt, self.ROUNDS)
        return hmac.compare_digest(digest.hex(), digest_hex)


class AuthThrottle:
    """Django cache-backed login and registration rate limiting.

    Rules:
    - 5 failed PIN attempts per employee -> locked for 5 minutes.
    - 20 failed PIN attempts per IP in 10-minute sliding window -> locked.
    - 5 registrations per IP in 10-minute sliding window -> blocked.
    """

    MAX_EMP_FAILURES = 5
    EMP_LOCK_SECONDS = 5 * 60
    IP_WINDOW_SECONDS = 10 * 60
    MAX_IP_FAILURES = 20
    MAX_IP_REGISTRATIONS = 5

    def __init__(
        self,
        cache_backend: BaseCache | None = None,
        now: Callable[[], float] = time.time,
    ) -> None:
        self._cache = cache_backend if cache_backend is not None else default_cache
        self._now = now

    def _emp_fail_key(self, employee_id: int) -> str:
        return f"clockin:emp_fail:{employee_id}"

    def _emp_lock_key(self, employee_id: int) -> str:
        return f"clockin:emp_lock:{employee_id}"

    def _ip_fail_key(self, client_ip: str) -> str:
        return f"clockin:ip_fail:{client_ip}"

    def _ip_reg_key(self, client_ip: str) -> str:
        return f"clockin:ip_reg:{client_ip}"

    def is_employee_locked(self, employee_id: int) -> bool:
        until = self._cache.get(self._emp_lock_key(employee_id))
        if until is None:
            return False
        if self._now() >= until:
            self._cache.delete(self._emp_lock_key(employee_id))
            self._cache.delete(self._emp_fail_key(employee_id))
            return False
        return True

    def record_employee_failure(self, employee_id: int) -> bool:
        count = int(self._cache.get(self._emp_fail_key(employee_id), 0)) + 1
        self._cache.set(self._emp_fail_key(employee_id), count, timeout=self.EMP_LOCK_SECONDS)
        if count >= self.MAX_EMP_FAILURES:
            self._cache.set(
                self._emp_lock_key(employee_id),
                self._now() + self.EMP_LOCK_SECONDS,
                timeout=self.EMP_LOCK_SECONDS,
            )
            return True
        return False

    def reset_employee(self, employee_id: int) -> None:
        self._cache.delete(self._emp_fail_key(employee_id))
        self._cache.delete(self._emp_lock_key(employee_id))

    def _recent_hits(self, key: str, window_seconds: int) -> list[float]:
        cutoff = self._now() - window_seconds
        hits = [t for t in self._cache.get(key, []) if t > cutoff]
        if hits:
            self._cache.set(key, hits, timeout=window_seconds)
        else:
            self._cache.delete(key)
        return hits

    def is_ip_login_blocked(self, client_ip: str) -> bool:
        return (
            len(self._recent_hits(self._ip_fail_key(client_ip), self.IP_WINDOW_SECONDS))
            >= self.MAX_IP_FAILURES
        )

    def record_ip_login_failure(self, client_ip: str) -> bool:
        key = self._ip_fail_key(client_ip)
        hits = self._recent_hits(key, self.IP_WINDOW_SECONDS)
        hits.append(self._now())
        self._cache.set(key, hits, timeout=self.IP_WINDOW_SECONDS)
        return len(hits) >= self.MAX_IP_FAILURES

    def is_ip_register_blocked(self, client_ip: str) -> bool:
        return (
            len(self._recent_hits(self._ip_reg_key(client_ip), self.IP_WINDOW_SECONDS))
            >= self.MAX_IP_REGISTRATIONS
        )

    def record_ip_registration(self, client_ip: str) -> None:
        key = self._ip_reg_key(client_ip)
        hits = self._recent_hits(key, self.IP_WINDOW_SECONDS)
        hits.append(self._now())
        self._cache.set(key, hits, timeout=self.IP_WINDOW_SECONDS)


class AuthService:
    """Employee registration and PIN authentication service."""

    def __init__(
        self,
        hasher: PinHasher | None = None,
        throttle: AuthThrottle | None = None,
    ) -> None:
        self.hasher = hasher or PinHasher()
        self.throttle = throttle or AuthThrottle()

    @staticmethod
    def find_employee_by_name(name: str) -> Employee | None:
        """Find employee using the same normalization as idx_employees_name."""
        target = normalize_name(name)
        if not target:
            return None
        normalized_expr = Lower(
            Func(
                Trim("name"),
                Value(r"\s+"),
                Value(" "),
                Value("g"),
                function="regexp_replace",
                output_field=TextField(),
            ),
            output_field=TextField(),
        )
        return (
            Employee.objects.annotate(_norm_name=normalized_expr)
            .filter(_norm_name=target)
            .first()
        )

    def register(
        self,
        name: str,
        pin: str,
        pin_confirm: str,
        client_ip: str = "unknown",
    ) -> Employee:
        if self.throttle.is_ip_register_blocked(client_ip):
            raise ServiceError("TOO_MANY_REQUESTS")
        clean = clean_name(name)
        if not clean or len(clean) > 80:
            raise ServiceError("INVALID_NAME")
        if not PIN_PATTERN.fullmatch(pin or ""):
            raise ServiceError("INVALID_PIN")
        if pin != pin_confirm:
            raise ServiceError("PIN_MISMATCH")
        if self.find_employee_by_name(clean) is not None:
            raise ServiceError("NAME_TAKEN")
        pin_hash = self.hasher.hash(pin)
        try:
            with transaction.atomic():
                emp = Employee.objects.create(
                    name=clean,
                    role=Employee.Role.WORKER,
                    is_active=True,
                    pin_hash=pin_hash,
                )
        except IntegrityError:
            raise ServiceError("NAME_TAKEN") from None
        self.throttle.record_ip_registration(client_ip)
        return emp

    def authenticate(
        self,
        employee_id: int | None,
        pin: str,
        client_ip: str = "unknown",
    ) -> Employee:
        emp = (
            Employee.objects.active().filter(pk=employee_id).first()
            if employee_id is not None
            else None
        )
        if emp is None:
            raise ServiceError("EMPLOYEE_NOT_FOUND")
        if self.throttle.is_employee_locked(emp.id) or self.throttle.is_ip_login_blocked(client_ip):
            raise ServiceError("LOCKED")
        if not PIN_PATTERN.fullmatch(pin or ""):
            raise ServiceError("INVALID_PIN")
        if not self.hasher.verify(pin, emp.pin_hash):
            emp_locked = self.throttle.record_employee_failure(emp.id)
            ip_blocked = self.throttle.record_ip_login_failure(client_ip)
            if emp_locked or ip_blocked:
                raise ServiceError("LOCKED")
            raise ServiceError("WRONG_PIN")
        self.throttle.reset_employee(emp.id)
        return emp

    login = authenticate
