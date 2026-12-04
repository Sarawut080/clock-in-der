"""Shared test fixtures, binary image stubs, and clock helpers."""
from __future__ import annotations

import struct
import zlib
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

BKK = ZoneInfo("Asia/Bangkok")

# Valid magic-byte payloads accepted by PhotoStorage
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64
WEBP = b"RIFF" + b"\x24\x00\x00\x00" + b"WEBP" + b"VP8 " + b"\x00" * 32
HEIC = b"\x00\x00\x00\x18ftypheic" + b"\x00" * 32


def tiny_png(width: int = 8, height: int = 8) -> bytes:
    """Create a real browser-renderable RGB PNG using stdlib only (no Pillow)."""

    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return (
            struct.pack(">I", len(data))
            + body
            + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)
        )

    raw = b"".join(b"\x00" + b"\x2f\x6f\x7f" * width for _ in range(height))
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )


class FakeClock:
    """Controllable clock in Asia/Bangkok for deterministic time tests."""

    def __init__(self, start: datetime | None = None) -> None:
        self.current = start or datetime(2026, 10, 25, 9, 0, 0, tzinfo=BKK)

    def now(self) -> datetime:
        return self.current

    def advance(self, **kwargs) -> None:
        self.current += timedelta(**kwargs)
