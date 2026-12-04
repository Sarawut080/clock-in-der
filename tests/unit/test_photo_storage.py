"""Unit tests for PhotoStorage magic-byte validation, size limits, and disk safety."""
from __future__ import annotations

import pytest

from attendance.services import PhotoStorage
from core.exceptions import ServiceError
from tests.helpers import HEIC, JPEG, WEBP, tiny_png


class TestPhotoStorage:
    @pytest.mark.parametrize(
        "payload,expected_ext",
        [
            (JPEG, ".jpg"),
            (tiny_png(), ".png"),
            (WEBP, ".webp"),
            (HEIC, ".heic"),
            (b"\x00\x00\x00\x18ftypmif1" + b"\x00" * 16, ".heic"),
        ],
    )
    def test_accepts_valid_magic_bytes_and_writes_file(self, tmp_path, payload, expected_ext):
        # Also verifies auto-mkdir when nested upload directory does not exist yet
        target_dir = tmp_path / "nested" / "uploads"
        assert not target_dir.exists()

        storage = PhotoStorage(upload_dir=target_dir)
        filename = storage.save(employee_id=7, content=payload)

        assert target_dir.is_dir()
        assert filename.startswith("7_")
        assert filename.endswith(expected_ext)
        assert storage.exists(filename) is True
        assert (target_dir / filename).read_bytes() == payload

    @pytest.mark.parametrize(
        "bad_payload",
        [
            b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>',
            b"<html><body>not an image</body></html>",
            b"GIF89a\x01\x00\x01\x00\x00\x00\x00;",
            b"MZ\x90\x00\x03\x00\x00\x00" + b"\x00" * 32,  # Windows PE/EXE
            b"random plain text payload",
        ],
    )
    def test_rejects_disallowed_file_types(self, tmp_path, bad_payload):
        storage = PhotoStorage(upload_dir=tmp_path / "uploads")
        with pytest.raises(ServiceError) as exc:
            storage.save(employee_id=1, content=bad_payload)
        assert exc.value.code == "INVALID_PHOTO"
        assert exc.value.status == 400

    def test_rejects_empty_payload(self, tmp_path):
        storage = PhotoStorage(upload_dir=tmp_path / "uploads")
        with pytest.raises(ServiceError) as exc:
            storage.save(employee_id=1, content=b"")
        assert exc.value.code == "PHOTO_REQUIRED"
        assert exc.value.status == 400

    def test_enforces_10mb_limit(self, tmp_path):
        storage = PhotoStorage(upload_dir=tmp_path / "uploads")

        # Exactly 10 MB is allowed
        exact_10mb = JPEG[:4] + b"\x00" * (PhotoStorage.MAX_BYTES - 4)
        fname = storage.save(employee_id=3, content=exact_10mb)
        assert storage.exists(fname) is True
        storage.delete(fname)
        assert storage.exists(fname) is False

        # 10 MB + 1 byte is rejected with 413 PHOTO_TOO_LARGE
        over_10mb = JPEG[:4] + b"\x00" * (PhotoStorage.MAX_BYTES - 3)
        with pytest.raises(ServiceError) as exc:
            storage.save(employee_id=3, content=over_10mb)
        assert exc.value.code == "PHOTO_TOO_LARGE"
        assert exc.value.status == 413

    def test_resolve_path_strips_directory_traversal(self, tmp_path):
        storage = PhotoStorage(upload_dir=tmp_path / "uploads")
        resolved = storage.resolve_path("../../etc/passwd")
        assert resolved.parent == storage.upload_dir
        assert resolved.name == "passwd"
