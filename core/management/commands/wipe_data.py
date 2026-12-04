"""Management command: wipe_data — safely truncate employees and attendance tables."""
from __future__ import annotations

from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection

from accounts.models import Employee
from attendance.models import Attendance


class Command(BaseCommand):
    help = "ล้างข้อมูลพนักงานและบันทึกเวลาทั้งหมด (ต้องยืนยันด้วย --confirm <ชื่อฐานข้อมูล>)"

    def add_arguments(self, parser) -> None:
        parser.add_argument(
            "--confirm",
            default="",
            help="ชื่อฐานข้อมูลที่จะล้าง — ต้องตรงกับชื่อฐานข้อมูลใน DATABASE_URL",
        )
        parser.add_argument(
            "--photos",
            action="store_true",
            help="ลบไฟล์รูปในโฟลเดอร์ uploads/ ด้วย",
        )

    def handle(self, *args, **options) -> None:
        with connection.cursor() as cursor:
            cursor.execute("SELECT current_database()")
            db_name = cursor.fetchone()[0]

        people = Employee.objects.count()
        events = Attendance.objects.count()
        upload_dir = Path(settings.UPLOAD_DIR)
        delete_photos: bool = options["photos"]
        photos = (
            [p for p in upload_dir.glob("*") if p.is_file() and p.name != ".gitkeep"]
            if delete_photos and upload_dir.exists()
            else []
        )

        photo_msg = (
            f", ไฟล์รูปใน {upload_dir.name}/ {len(photos)} ไฟล์"
            if delete_photos
            else " (ไฟล์รูปไม่ถูกลบ — เพิ่ม --photos ถ้าต้องการ)"
        )
        summary = f"ฐานข้อมูล {db_name!r}: พนักงาน {people} คน, รายการเวลา {events} รายการ{photo_msg}"

        if options["confirm"] != db_name:
            extra = " --photos" if delete_photos else ""
            raise CommandError(
                f"จะลบถาวร: {summary}\n"
                f"ถ้าแน่ใจ รันซ้ำพร้อมพิมพ์ชื่อฐานข้อมูลยืนยัน:  python manage.py wipe_data --confirm {db_name}{extra}"
            )

        with connection.cursor() as cursor:
            cursor.execute("TRUNCATE attendance, employees RESTART IDENTITY CASCADE")

        for photo in photos:
            photo.unlink(missing_ok=True)

        self.stdout.write(
            self.style.SUCCESS(
                f"ล้างแล้ว: {summary}\nพนักงานคนต่อไปที่ลงทะเบียนจะได้ id 1 ใหม่"
            )
        )
