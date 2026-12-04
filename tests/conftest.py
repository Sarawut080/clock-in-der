"""Pytest configuration and shared fixtures for Django 5.2 + PostgreSQL clockin_test."""
from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from urllib.parse import unquote, urlparse

import pytest
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

DEMO_PIN = "123456"
TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "").strip()


def _parse_test_db_url() -> dict[str, str]:
    if not TEST_DATABASE_URL:
        raise pytest.UsageError(
            "TEST_DATABASE_URL is not set in .env — refusing to run tests against main DB."
        )
    parsed = urlparse(TEST_DATABASE_URL)
    db_name = unquote(parsed.path.lstrip("/"))
    if not db_name.endswith("_test"):
        raise pytest.UsageError(
            f"Safety guard: TEST_DATABASE_URL database {db_name!r} must end with '_test'."
        )
    return {
        "NAME": db_name,
        "USER": unquote(parsed.username or ""),
        "PASSWORD": unquote(parsed.password or ""),
        "HOST": parsed.hostname or "127.0.0.1",
        "PORT": str(parsed.port or 5432),
    }


@pytest.fixture(scope="session")
def django_db_modify_db_settings() -> None:
    """Point Django's default DB strictly at clockin_test (never mutate main clockin)."""
    from django.conf import settings

    test_cfg = _parse_test_db_url()
    settings.DATABASES["default"].update(
        {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": test_cfg["NAME"],
            "USER": test_cfg["USER"],
            "PASSWORD": test_cfg["PASSWORD"],
            "HOST": test_cfg["HOST"],
            "PORT": test_cfg["PORT"],
        }
    )


@pytest.fixture(scope="session")
def django_db_setup(django_db_modify_db_settings, django_db_blocker) -> None:
    """Use pre-existing PostgreSQL clockin_test without requiring CREATEDB privilege."""
    from django.core.management import call_command
    from django.db import connection

    with django_db_blocker.unblock():
        connection.close()
        with connection.cursor() as cursor:
            cursor.execute("SELECT current_database()")
            active_db = cursor.fetchone()[0]
        if not active_db.endswith("_test"):
            raise RuntimeError(
                f"ABORT: Refusing to run migrations/tests on non-test DB {active_db!r}."
            )
        call_command("migrate", verbosity=0, interactive=False)
        with connection.cursor() as cursor:
            cursor.execute("TRUNCATE attendance, employees RESTART IDENTITY CASCADE")
        yield
        with connection.cursor() as cursor:
            cursor.execute("TRUNCATE attendance, employees RESTART IDENTITY CASCADE")
        connection.close()


@pytest.fixture(autouse=True)
def _isolate_cache_and_uploads(settings, tmp_path) -> None:
    """Ensure every test starts with a clean throttle cache and isolated upload folder."""
    from django.core.cache import cache

    cache.clear()
    settings.UPLOAD_DIR = tmp_path / "uploads"
    yield
    cache.clear()


@pytest.fixture
def make_employee(db):
    """Factory fixture to create an Employee with a hashed 6-digit PIN."""
    from accounts.models import Employee
    from accounts.services import PinHasher

    hasher = PinHasher()

    def _make(
        name: str = "สมหญิง รักงาน",
        pin: str = "123456",
        role: str = Employee.Role.WORKER,
        is_active: bool = True,
    ) -> Employee:
        return Employee.objects.create(
            name=name,
            role=role,
            is_active=is_active,
            pin_hash=hasher.hash(pin),
        )

    return _make


@pytest.fixture
def seeded_db(db, settings):
    """Run seed_demo into clockin_test for tests needing the 5 demo employees + history."""
    from django.core.management import call_command

    call_command("seed_demo")
    return settings.UPLOAD_DIR


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _wait_for_server(url: str, timeout: float = 20.0) -> None:
    deadline = time.time() + timeout
    last_err: Exception | None = None
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as resp:
                if resp.status < 500:
                    return
        except Exception as exc:  # noqa: BLE001
            last_err = exc
        time.sleep(0.15)
    raise RuntimeError(f"Live Django server at {url} did not become ready: {last_err}")


@pytest.fixture(scope="session")
def live_url(tmp_path_factory):
    """Start a real Django HTTP server on a random port against PostgreSQL clockin_test."""
    test_cfg = _parse_test_db_url()
    upload_dir = tmp_path_factory.mktemp("e2e_uploads")
    port = _free_port()
    base = f"http://127.0.0.1:{port}"

    env = {
        **os.environ,
        "DATABASE_URL": TEST_DATABASE_URL,
        "TEST_DATABASE_URL": TEST_DATABASE_URL,
        "CLOCKIN_UPLOAD_DIR": str(upload_dir),
        "DJANGO_DEBUG": "true",
        "DJANGO_ALLOWED_HOSTS": "127.0.0.1,localhost",
        "PYTHONUNBUFFERED": "1",
    }

    manage_py = str(BASE_DIR / "manage.py")
    # Ensure migrations, clean clockin_test, and seed_demo before starting server
    subprocess.run(
        [sys.executable, manage_py, "migrate", "--noinput"],
        env=env,
        cwd=str(BASE_DIR),
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        [sys.executable, manage_py, "wipe_data", "--confirm", test_cfg["NAME"]],
        env=env,
        cwd=str(BASE_DIR),
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        [sys.executable, manage_py, "seed_demo"],
        env=env,
        cwd=str(BASE_DIR),
        check=True,
        capture_output=True,
        text=True,
    )

    proc = subprocess.Popen(
        [sys.executable, manage_py, "runserver", f"127.0.0.1:{port}", "--noreload"],
        env=env,
        cwd=str(BASE_DIR),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        _wait_for_server(f"{base}/login/")
        yield base
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
        subprocess.run(
            [sys.executable, manage_py, "wipe_data", "--confirm", test_cfg["NAME"]],
            env=env,
            cwd=str(BASE_DIR),
            check=False,
            capture_output=True,
            text=True,
        )


@pytest.fixture(scope="session")
def base_url(live_url):
    return live_url
