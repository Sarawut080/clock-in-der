# คู่มือปฏิบัติงาน: จัดการผู้ใช้ ข้อมูล และรันชุดทดสอบ

คู่มือรวมคำสั่งสำเร็จรูปสำหรับดูแลระบบและตรวจสอบความถูกต้องของโค้ด

---

## 1. รีเซ็ต PIN ให้พนักงานที่ลืมรหัส

```powershell
.\.venv\Scripts\python.exe manage.py reset_pin "สมหญิง รักงาน"
```

ระบบจะสุ่มหรือตั้ง PIN 6 หลักใหม่ให้ พร้อมแสดงคำเตือนหากบัญชีพนักงานคนนั้นถูกปิดใช้งาน (`is_active=False`)

---

## 2. เข้าใช้งาน Django Admin (`/admin/`)

1. สร้างบัญชีผู้ดูแลระบบ (Superuser) ครั้งแรก:
   ```powershell
   .\.venv\Scripts\python.exe manage.py createsuperuser
   ```
2. เปิด `http://127.0.0.1:8000/admin/`
3. จัดการข้อมูลได้ 2 ส่วน:
   - **Employees (`accounts`):** ค้นหาชื่อ, กรองตามบทบาท/สถานะเปิดใช้งาน, และใช้ Action รีเซ็ต PIN
   - **Attendances (`attendance`):** เปิดดูประวัติลงเวลาแบบ **อ่านอย่างเดียว** (ไม่สามารถแก้ไขหรือลบได้ตามกฎ BR4)

---

## 3. ล้างข้อมูลเดโมก่อนเริ่มใช้งานจริง

ตรวจสอบรายการที่จะถูกลบก่อนแบบ Dry-run (ยังไม่ลบจริง):

```powershell
.\.venv\Scripts\python.exe manage.py wipe_data
```

เมื่อตรวจแล้วว่าตรงชื่อฐานข้อมูลที่ต้องการ จึงยืนยันการลบ (เพิ่ม `--photos` หากต้องการลบไฟล์รูปใน `uploads/` ด้วย):

```powershell
.\.venv\Scripts\python.exe manage.py wipe_data --confirm clockin --photos
```

---

## 4. สำรองฐานข้อมูลและไฟล์รูปถ่าย

```powershell
powershell -ExecutionPolicy Bypass -File scripts\backup.ps1
```

สคริปต์จะอ่าน `DATABASE_URL` จาก `.env`, รัน `pg_dump -Fc`, ตรวจสอบไฟล์ dump ด้วย `pg_restore --list`, คัดลอกโฟลเดอร์ `uploads/` ไปเก็บใน `backups\<วันที่-เวลา>\` และลบสำเนาที่เก่าเกิน 30 วันอัตโนมัติ

---

## 5. รันชุดทดสอบอัตโนมัติ (`pytest-django` + Playwright)

ชุดทดสอบทุกข้อรันกับฐานข้อมูล **`TEST_DATABASE_URL` (`clockin_test`) เท่านั้น** ไม่กระทบฐานข้อมูลใช้งานจริง (`clockin`)

1. ติดตั้งแพ็กเกจทดสอบ (ครั้งแรกเท่านั้น):
   ```powershell
   .\.venv\Scripts\pip.exe install -r requirements-dev.txt
   .\.venv\Scripts\python.exe -m playwright install chromium
   ```
2. รันทดสอบ Unit + Integration (เร็ว ~10 วินาที):
   ```powershell
   .\.venv\Scripts\python.exe -m pytest -m "not e2e"
   ```
3. รันทดสอบ End-to-End บนเบราว์เซอร์ Chromium จริง:
   ```powershell
   .\.venv\Scripts\python.exe -m pytest -m e2e
   ```
4. ตรวจความสมบูรณ์ของโปรเจกต์และ Migration:
   ```powershell
   .\.venv\Scripts\python.exe manage.py check
   .\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
   ```
