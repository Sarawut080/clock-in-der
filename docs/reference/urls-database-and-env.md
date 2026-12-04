# คู่มืออ้างอิง: URLs, ฐานข้อมูล, ตัวแปรสภาพแวดล้อม และคำสั่ง CLI

เอกสารอ้างอิงเชิงเทคนิค (Reference) ที่ตรวจสอบตรงกับโค้ดจริงของระบบ `clock-in-der` (`timeinout`)

---

## 1. ตารางเส้นทาง URL (URL Routing)

| Method | Path | URL Name | App / View | สิทธิ์เข้าถึง | หน้าที่ |
|---|---|---|---|---|---|
| `GET` | `/health/` | `health` | `core.views.health_view` | สาธารณะ | ตรวจสอบสถานะเซิร์ฟเวอร์ (`200 OK` JSON) |
| `GET`, `POST` | `/login/` | `login` | `accounts.views.login_view` | ยังไม่ล็อกอิน | เข้าสู่ระบบด้วยชื่อพนักงาน + PIN 6 หลัก |
| `GET`, `POST` | `/register/` | `register` | `accounts.views.register_view` | ยังไม่ล็อกอิน | ลงทะเบียนพนักงานใหม่ + ตั้ง PIN 6 หลัก |
| `POST` | `/logout/` | `logout` | `accounts.views.logout_view` | ทุกคน | ล้าง Session และกลับไปหน้า `/login/` |
| `GET` | `/` | `worker` | `attendance.views.worker_view` | ล็อกอินแล้ว | หน้าบันทึกเวลาเข้า-ออกงานและชั่วโมงวันนี้ |
| `POST` | `/clock/` | `clock` | `attendance.views.clock_submit_view` | ล็อกอินแล้ว | บันทึกเข้า/ออกงานพร้อมอัปโหลดรูปถ่าย |
| `GET` | `/me/today/` | `me_today` | `attendance.views.me_today_json_view` | ล็อกอินแล้ว | คืนข้อมูลชั่วโมงวันนี้แบบ JSON สำหรับ live ticker |
| `GET` | `/photos/<filename>/` | `photo_serve` | `attendance.views.photo_serve_view` | ล็อกอินแล้ว | ให้บริการไฟล์รูปถ่ายประกอบการลงเวลา |
| `GET` | `/boss/` | `boss` | `reports.views.boss_dashboard_view` | ล็อกอินแล้ว | หน้าแดชบอร์ดสรุปรายงานย้อนหลังและ KPI |
| `GET`, `POST` | `/admin/` | Django Admin | `django.contrib.admin` | Superuser | หน้าจัดการข้อมูลผู้ดูแลระบบ |

---

## 2. โครงสร้างฐานข้อมูล (ER Diagram & Constraints)

```mermaid
erDiagram
    EMPLOYEES ||--o{ ATTENDANCE : "has many"
    EMPLOYEES {
        serial id PK
        text name "NOT NULL, unique index idx_employees_name"
        varchar role "worker | boss (default: worker)"
        boolean is_active "default: true"
        text pin_hash "PBKDF2-HMAC-SHA256 (200,000 rounds)"
        timestamptz created_at "auto_now_add"
    }
    ATTENDANCE {
        serial id PK
        integer employee_id FK "ON DELETE PROTECT"
        varchar type "CHECK (type IN ('in', 'out'))"
        timestamptz recorded_at "indexed"
        text photo_path "NOT NULL"
        text note "nullable"
    }
```

### ข้อกำหนดระดับ PostgreSQL (สร้างผ่าน Migrations)
- **`accounts/migrations/0002_pg_constraints.py`:**
  - Unique functional index `idx_employees_name` บน `lower(regexp_replace(btrim(name), '\s+', ' ', 'g'))` ป้องกันชื่อซ้ำจากการเว้นวรรคหรือตัวพิมพ์เล็ก/ใหญ่
- **`attendance/migrations/0002_pg_trigger.py`:**
  - Trigger `attendance_no_update_delete` (`BEFORE UPDATE OR DELETE ON attendance`) บังคับกฎ **BR4 (Append-Only)** ห้ามแก้ไขหรือลบประวัติการลงเวลาในระดับฐานข้อมูล

### เปรียบเทียบ RDBMS ที่รองรับใน Django

| RDBMS | เหมาะสำหรับ | สถานะในโปรเจกต์นี้ |
|---|---|---|
| **PostgreSQL 17** | Production (รองรับ Concurrency, ACID, Functional Index, Trigger BR4) | **ใช้งานหลัก** (ผ่าน `psycopg 3` ใน `timeinout/settings.py`) |
| **MySQL / MariaDB** | Production ทางเลือกทั่วไป | รองรับผ่าน Django ORM (ต้องปรับ Trigger/Index syntax) |
| **SQLite** | ทดสอบเบื้องต้นบนเครื่องเดียว | ไม่ใช้ในโปรเจกต์นี้ (บังคับ PostgreSQL เพื่อความตรงกันระหว่าง dev/test/prod) |

---

## 3. ตัวแปรสภาพแวดล้อม (`.env`)

| ตัวแปร | จำเป็น | ค่าเริ่มต้น | คำอธิบาย |
|---|---|---|---|
| `DATABASE_URL` | จำเป็น | — | PostgreSQL URL สำหรับใช้งานจริง เช่น `postgresql://clockin:pass@localhost:5433/clockin` |
| `TEST_DATABASE_URL` | จำเป็นสำหรับเทสต์ | — | PostgreSQL URL สำหรับ `pytest` (ชื่อ DB ต้องลงท้ายด้วย `_test`) |
| `DJANGO_SECRET_KEY` | แนะนำใน Prod | ค่าสำหรับ LAN dev | คีย์ลับสำหรับลงนาม Session และ CSRF |
| `DJANGO_DEBUG` | ไม่จำเป็น | `true` | ตั้งเป็น `false` เมื่อขึ้น Production |
| `DJANGO_ALLOWED_HOSTS` | ไม่จำเป็น | `*` | รายชื่อ Host/IP ที่อนุญาต (คั่นด้วยจุลภาค) |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | ไม่จำเป็น | `https://*.trycloudflare.com` | Origin ที่อนุญาตให้ส่ง POST ผ่าน HTTPS proxy/tunnel |
| `CLOCKIN_UPLOAD_DIR` | ไม่จำเป็น | `<BASE_DIR>/uploads` | โฟลเดอร์เก็บไฟล์รูปถ่าย |

---

## 4. คำสั่ง `manage.py`

| คำสั่ง | แอปเจ้าของ | หน้าที่ |
|---|---|---|
| `manage.py check` | Django | ตรวจสอบความสมบูรณ์ของการตั้งค่าและ Models |
| `manage.py migrate` | Django | สร้างและอัปเดตตาราง, Index และ Trigger บน PostgreSQL |
| `manage.py seed_demo` | `core` | เติมข้อมูลพนักงานและประวัติย้อนหลังตัวอย่าง (เฉพาะ DB ว่าง) |
| `manage.py wipe_data [--confirm <db>] [--photos]` | `core` | ล้างข้อมูลใน DB (รันเปล่าจะเป็น Dry-run) |
| `manage.py reset_pin "<ชื่อพนักงาน>"` | `accounts` | รีเซ็ต PIN 6 หลักให้พนักงาน |
