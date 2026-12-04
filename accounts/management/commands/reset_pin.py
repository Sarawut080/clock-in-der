"""Management command: reset_pin — reset an employee's 6-digit PIN."""
from __future__ import annotations

import getpass

from django.core.management.base import BaseCommand, CommandError

from accounts.services import PIN_PATTERN, AuthService, PinHasher, clean_name


class Command(BaseCommand):
    help = "ตั้ง PIN ใหม่ให้พนักงานที่ลืมรหัส (เตือนถ้าบัญชีพนักงานถูกปิดใช้งาน)"

    def add_arguments(self, parser) -> None:
        parser.add_argument("name", help="ชื่อ-นามสกุลของพนักงาน")
        parser.add_argument(
            "--pin",
            default=None,
            help="ระบุ PIN 6 หลักโดยตรง (ไม่ระบุ = ถามผ่านหน้าจอแบบไม่แสดงตัวอักษร)",
        )

    def handle(self, *args, **options) -> None:
        raw_name = options["name"]
        emp = AuthService.find_employee_by_name(clean_name(raw_name))
        if emp is None:
            raise CommandError(f"ไม่พบพนักงานชื่อ {raw_name!r}")

        if not emp.is_active:
            self.stdout.write(
                self.style.WARNING(
                    f"คำเตือน: บัญชีพนักงาน {emp.name} ถูกปิดใช้งานอยู่ (is_active=False) จะไม่สามารถเข้าสู่ระบบได้จนกว่าจะเปิดใช้งาน"
                )
            )

        pin = options["pin"]
        if pin is None:
            pin = getpass.getpass(f"PIN ใหม่ของ {emp.name} (ตัวเลข 6 หลัก): ")
            if not PIN_PATTERN.fullmatch(pin):
                raise CommandError("PIN ต้องเป็นตัวเลข 6 หลัก")
            confirm = getpass.getpass("ใส่ PIN อีกครั้ง: ")
            if confirm != pin:
                raise CommandError("PIN 2 ช่องไม่ตรงกัน")
        else:
            if not PIN_PATTERN.fullmatch(pin):
                raise CommandError("PIN ต้องเป็นตัวเลข 6 หลัก")

        emp.pin_hash = PinHasher().hash(pin)
        emp.save(update_fields=["pin_hash"])

        self.stdout.write(
            self.style.SUCCESS(f"ตั้ง PIN ใหม่ให้ {emp.name} เรียบร้อยแล้ว")
        )
