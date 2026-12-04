# clock-in-der

ระบบบันทึกเวลาเข้า-ออกงานด้วยรูปถ่าย — พนักงานเปิดเว็บบนมือถือ ลงทะเบียน/เข้าสู่ระบบด้วยชื่อ + PIN 6 หลัก ถ่ายรูปตัวเองแล้วกดเข้างาน/ออกงาน ระบบนับชั่วโมงเทียบเกณฑ์ 8 ชม. และมีแดชบอร์ดสำหรับหัวหน้างานเพื่อตรวจดูย้อนหลังพร้อมรูปถ่าย

**Stack:** Python 3.12 · **Django 5.2 (2-Layer Modular MVT)** · **PostgreSQL 17** (`psycopg` 3) · **Waitress WSGI (`timeinout.wsgi:application`)** · Self-hosted `IBM Plex Sans Thai` · `pytest-django` + Playwright  
**การใช้งาน:** เครื่อง Windows 1 เครื่องเปิดตลอด ใช้ผ่าน Wi-Fi/LAN เดียวกัน (HTTP)

| ถ้าต้องการ… | ไปที่ |
|---|---|
| บทปฏิบัติการทีละขั้น (Clone → PostgreSQL → Cloudflare Tunnel) | [`docs/tutorials/01-setup-and-cloudflare-lab.md`](docs/tutorials/01-setup-and-cloudflare-lab.md) |
| ศูนย์รวมเอกสารทั้งหมด (Diátaxis + ADR) | [`docs/README.md`](docs/README.md) |
| สถาปัตยกรรม 3-Tier & 2-Layer Django MVT | [`docs/explanation/architecture.md`](docs/explanation/architecture.md) |
| คู่มืออ้างอิง URLs / ER Diagram / `.env` / CLI | [`docs/reference/urls-database-and-env.md`](docs/reference/urls-database-and-env.md) |
| คู่มือรันจริง Windows LAN (Waitress) | [`docs/how-to/deploy-windows-lan.md`](docs/how-to/deploy-windows-lan.md) |
| บันทึกการตัดสินใจสถาปัตยกรรม (ADRs) | [`docs/decisions/ADR-001-django-2layer-mvt.md`](docs/decisions/ADR-001-django-2layer-mvt.md) |

---

## การติดตั้งและเริ่มใช้งาน

### Quick Start (ตั้งแต่ Clone จนเปิดใช้งานผ่าน Cloudflare Tunnel บนมือถือ)
```powershell
git clone https://github.com/Sarawut080/clock-in-der.git
cd clock-in-der
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
copy .env.example .env   # แก้ DATABASE_URL ให้ตรง PostgreSQL เครื่องตัวเอง
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo
.\.venv\Scripts\python.exe manage.py runserver 0.0.0.0:8000
```

เปิดอีกหน้าต่าง PowerShell เพื่อสร้างลิงก์ HTTPS สาธารณะผ่าน **Cloudflare Quick Tunnel** (เปิดบนมือถือ 4G/5G/Wi-Fi ใดก็ได้; `timeinout/settings.py` รองรับ `CSRF_TRUSTED_ORIGINS = ["https://*.trycloudflare.com"]` ไว้แล้ว):
```powershell
# ติดตั้ง cloudflared ครั้งแรก (Windows)
winget install --id Cloudflare.cloudflared -e --accept-source-agreements --accept-package-agreements

# เปิด Tunnel ชี้มาที่พอร์ต 8000 (ใช้ --protocol http2 เพื่อเลี่ยงปัญหาเครือข่ายบล็อก UDP/QUIC)
cloudflared tunnel --protocol http2 --url http://127.0.0.1:8000
```
นำลิงก์ `https://<random>.trycloudflare.com/login/` ที่ได้ไปเปิดบนมือถือได้เลย

### 1. ตั้งฐานข้อมูล (PostgreSQL 17)
เครื่องพัฒนานี้ใช้ **PostgreSQL 17** พอร์ต **5433** (หากใช้พอร์ตอื่นให้ปรับใน `.env` ให้ตรงกัน)

1. สร้าง user `clockin` และฐานข้อมูล `clockin` (ใช้งานจริง) + `clockin_test` (ชุดทดสอบ):
   ```powershell
   & "C:\Program Files\PostgreSQL\17\bin\psql.exe" -p 5433 -U postgres -f db\00_setup.sql
   ```
2. คัดลอก `.env.example` เป็น `.env` แล้วตั้งค่า `DATABASE_URL` และ `TEST_DATABASE_URL` (ห้าม commit `.env` ขึ้น git)

### 2. ติดตั้ง Python dependencies และสร้างตาราง
```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe manage.py migrate
```

### 3. เติมข้อมูลเดโม (ทางเลือกสำหรับทดสอบ)
```powershell
.venv\Scripts\python.exe manage.py seed_demo
```
ข้อมูลเดโมประกอบด้วยผู้ใช้ 5 คน (PIN `123456` ทุกคน):
- **ผู้ใช้งานที่เปิดใช้งาน (`is_active=True`):** `สมชาย ใจดี` (`boss`), `สมหญิง รักงาน`, `วิชัย ตั้งใจ`, `มานี มีสุข` (`worker`) — เข้าได้ทั้งหน้าบันทึกเวลา (`/`) และหน้าแดชบอร์ด (`/boss/`) ตาม Use Case เดิม
- **ปิดใช้งาน (`is_active=False`):** พนักงานตัวอย่าง 1 คน (เข้าสู่ระบบไม่ได้)

### 4. รันเซิร์ฟเวอร์
```powershell
# โหมดพัฒนา (Development)
.venv\Scripts\python.exe manage.py runserver 0.0.0.0:8000

# โหมดใช้งานจริงบน Windows LAN (Waitress WSGI — timeinout.wsgi:application)
scripts\start-server.cmd
```
เปิดเบราว์เซอร์ไปที่ `http://localhost:8000/login/` (หรือ `http://<IP-เครื่องเซิร์ฟเวอร์>:8000/login/` จากมือถือในวง Wi-Fi เดียวกัน) และสามารถตรวจสอบความพร้อมของเซิร์ฟเวอร์ได้ที่ `GET /health/` (`{"ok": true, "status": "healthy"}`)

---

## บทบาทและสิทธิ์การใช้งาน (RBAC)

ระบบใช้ **Django Database-Backed Sessions** (`HttpOnly`, `SameSite=Lax`, อายุ 30 วัน) ร่วมกับ Role-Based Access Control (กำหนดสิทธิ์ใน `accounts/decorators.py`):

| บทบาท | หน้าบันทึกเวลา (`/`) | หน้าแดชบอร์ด (`/boss/`) | การดูรูปถ่าย (`/photos/<filename>/`) | Health Check (`/health/`) |
|---|---|---|---|---|
| **สาธารณะ / ไม่ล็อกอิน** | เปลี่ยนเส้นทางไป `/login/` | เปลี่ยนเส้นทางไป `/login/` | เปลี่ยนเส้นทางไป `/login/` | เข้าถึงได้ (`200 OK` JSON) |
| **พนักงานที่ล็อกอิน (`worker` / `boss`)** | เข้าถึงได้ (บันทึกวันละ 1 รอบ: เข้า → ออก) + แสดงปุ่มไปหน้าแดชบอร์ด | เข้าถึงได้ (กรองช่วงวัน/พนักงาน, KPI 3 สถานะ, ดูรูปประกอบ) | ดูรูปประกอบการลงเวลาได้เมื่อเข้าสู่ระบบแล้ว | เข้าถึงได้ (`200 OK` JSON) |
| **ผู้ดูแลระบบ (`/admin/`)** | จัดการผ่าน Django Admin (`accounts.Employee` ค้นหา/กรอง/รีเซ็ต PIN; `attendance.Attendance` อ่านอย่างเดียวตามกฎ BR4) | — | — | เข้าถึงได้ (`200 OK` JSON) |

---

## คำสั่งที่ใช้บ่อย

```powershell
# ตรวจสอบความสมบูรณ์ของโปรเจกต์ Django
.venv\Scripts\python.exe manage.py check

# รันเซิร์ฟเวอร์ใช้งานจริง (Waitress WSGI -> timeinout.wsgi:application, กำหนดพอร์ตผ่าน PORT)
set PORT=8000
scripts\start-server.cmd

# คำสั่งดูแลระบบ (Django Management Commands)
.venv\Scripts\python.exe manage.py migrate
.venv\Scripts\python.exe manage.py seed_demo                               # core: เติมข้อมูลเดโม
.venv\Scripts\python.exe manage.py reset_pin "ชื่อ-นามสกุล"                # accounts: รีเซ็ต PIN พนักงาน
.venv\Scripts\python.exe manage.py wipe_data                               # core: แสดงรายการที่จะลบ (Dry-run)
.venv\Scripts\python.exe manage.py wipe_data --confirm clockin --photos    # core: ลบข้อมูลจริงพร้อมรูปถ่าย

# ทดสอบ (pytest-django + Playwright — รันกับ clockin_test เท่านั้น ไม่แตะฐานข้อมูลจริง)
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m playwright install chromium                    # ครั้งแรกเท่านั้น
.venv\Scripts\python.exe -m pytest -m "not e2e"                            # Unit + Integration (เร็ว)
.venv\Scripts\python.exe -m pytest -m e2e                                  # End-to-End บน Chromium จริง
.venv\Scripts\python.exe -m pytest                                         # ทดสอบทั้งหมด

# สำรองข้อมูล (PostgreSQL dump + โฟลเดอร์ uploads/) -> backups\<วันที่-เวลา>\
powershell -ExecutionPolicy Bypass -File scripts\backup.ps1
```

---

## โครงสร้างโปรเจกต์ (2-Layer Django 5.2 MVT)

โปรเจกต์แบ่งสถาปัตยกรรมเป็น 2 ชั้นอย่างชัดเจน: **Layer 1: Project Level (`timeinout/`)** และ **Layer 2: App Level (4 Uniform MVT Apps: `core`, `accounts`, `attendance`, `reports`)**

```text
clock-in-der/
├── manage.py
├── timeinout/                             # Layer 1: Project Level (Settings, Root URLs, WSGI/ASGI)
│   ├── settings.py                        # PostgreSQL (Asia/Bangkok), Sessions, Middleware, Static
│   ├── urls.py                            # Root URLconf (/admin/ + include core, accounts, attendance, reports)
│   ├── wsgi.py                            # WSGI entrypoint สำหรับ Waitress (timeinout.wsgi:application)
│   └── asgi.py                            # ASGI entrypoint
├── core/                                  # Layer 2 — App 1: Shared Infrastructure & Theme
│   ├── middleware.py                      # SecurityHeadersMiddleware (CSP/No-Store), MaxUploadSizeMiddleware
│   ├── exceptions.py                      # Domain exceptions กลาง
│   ├── utils.py                           # Shared helper utilities
│   ├── views.py                           # health_view (/health/), permission_denied_view (403)
│   ├── urls.py                            # URL name: health (/health/)
│   ├── management/commands/               # seed_demo, wipe_data
│   ├── templates/core/                    # base.html, 403.html
│   └── static/core/                       # css/style.css, fonts/ (IBM Plex Sans Thai)
├── accounts/                              # Layer 2 — App 2: Identity, Auth & RBAC
│   ├── models.py                          # Employee (table: employees)
│   ├── migrations/                        # 0001_initial + 0002_pg_constraints (idx_employees_name)
│   ├── services.py                        # PinHasher, AuthThrottle, AuthService
│   ├── decorators.py                      # @employee_login_required, @boss_required, @anonymous_only
│   ├── forms.py                           # LoginForm, RegisterForm
│   ├── views.py                           # login_view, register_view, logout_view
│   ├── urls.py                            # URL names: login, register, logout
│   ├── admin.py                           # Django Admin สำหรับ Employee (ค้นหา/กรอง/รีเซ็ต PIN)
│   ├── management/commands/               # reset_pin
│   └── templates/accounts/                # login.html, register.html
├── attendance/                            # Layer 2 — App 3: Core Clocking & Photo Storage
│   ├── models.py                          # Attendance (table: attendance) + CheckConstraint + Indexes
│   ├── migrations/                        # 0001_initial + 0002_pg_trigger (attendance_no_update_delete BR4)
│   ├── services.py                        # PhotoStorage, DaySummary, AttendanceSummarizer, ClockService
│   ├── forms.py                           # ClockForm
│   ├── views.py                           # worker_view, clock_submit_view, me_today_json_view, photo_serve_view
│   ├── urls.py                            # URL names: worker (/), clock (/clock/), me_today (/me/today/), photo_serve
│   ├── admin.py                           # Django Admin สำหรับ Attendance (อ่านอย่างเดียวตามกฎ BR4)
│   ├── templates/attendance/              # worker.html
│   └── static/attendance/                 # js/worker.js
├── reports/                               # Layer 2 — App 4: Boss Dashboard & Analytics
│   ├── services.py                        # ReportService
│   ├── forms.py                           # BossFilterForm
│   ├── views.py                           # boss_dashboard_view (/boss/)
│   ├── urls.py                            # URL name: boss (/boss/)
│   ├── templates/reports/                 # boss.html
│   └── static/reports/                    # js/boss.js
├── docs/                                  # เอกสารมาตรฐาน Diátaxis + ADR
│   ├── README.md                          # สารบัญกลางสำหรับนักศึกษา
│   ├── tutorials/                         # 01-setup-and-cloudflare-lab.md
│   ├── how-to/                            # manage-users-and-tests.md, deploy-windows-lan.md
│   ├── explanation/                       # architecture.md (3-Tier + 2-Layer MVT)
│   ├── reference/                         # urls-database-and-env.md (URLs, ER, .env, CLI)
│   └── decisions/                         # ADR-001, ADR-002
├── scripts/
│   ├── start-server.cmd                   # ASCII-only batch รัน Waitress WSGI (timeinout.wsgi:application)
│   └── backup.ps1                         # สคริปต์สำรองฐานข้อมูลและรูปถ่าย
├── db/
│   └── 00_setup.sql                       # สร้าง role clockin และฐานข้อมูล clockin / clockin_test
├── tests/                                 # unit/, integration/, e2e/ (pytest-django + Playwright)
└── uploads/                               # รูปถ่ายยืนยันตัวตน (ไม่ขึ้น git — ต้องสำรองคู่ฐานข้อมูล)
```

---

## กติกาธุรกิจและมาตรการความปลอดภัยที่บังคับใช้

- **BR1 / BR9 (รูปถ่ายยืนยันตัวตน):** ต้องมีรูปถ่ายทุกครั้ง ตรวจสอบชนิดไฟล์จาก Magic Bytes จริง (JPEG/PNG/WebP/HEIC) จำกัดขนาดไม่เกิน 10 MB (`core.middleware.MaxUploadSizeMiddleware`) ฝั่งมือถือย่อรูปผ่าน Canvas สูงสุด 1280px และตัดข้อมูล EXIF/พิกัดออกก่อนส่ง
- **BR2 / BR3 (เวลาเซิร์ฟเวอร์ & วันละ 1 รอบ):** ใช้เวลาจากเซิร์ฟเวอร์ (`Asia/Bangkok`) เท่านั้น ทำงานภายใต้ `@transaction.atomic` + `select_for_update()` ใน `attendance.services.ClockService` เพื่อป้องกัน race condition และห้ามลงเวลาซ้ำ
- **BR4 (Append-Only Audit Trail):** Trigger `attendance_no_update_delete` ใน PostgreSQL (`attendance/migrations/0002_pg_trigger.py`) ป้องกัน `UPDATE` และ `DELETE` ระดับฐานข้อมูล พร้อมปิดสิทธิ์แก้ไข/ลบใน Django Admin (`attendance/admin.py`)
- **BR6–BR8 (ความปลอดภัยบัญชี):** เข้ารหัส PIN ด้วย PBKDF2-HMAC-SHA256 (200,000 รอบ) ใน `accounts.services.PinHasher`, จำกัดการลองผิด (ล็อกบัญชี 5 ครั้ง / ล็อก IP 20 ครั้ง) ใน `AuthThrottle`, และ Functional Unique Index `idx_employees_name` (`accounts/migrations/0002_pg_constraints.py`) ป้องกันชื่อซ้ำหลังตัดช่องว่าง/ตัวพิมพ์เล็ก-ใหญ่
- **HTTP Security & CSP:** บังคับ `Cache-Control: no-store`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: same-origin`, CSRF Protection และ Strict CSP (`style-src 'self'`, `script-src 'self'`) ผ่าน `core.middleware.SecurityHeadersMiddleware`

---

## ข้อควรระวังในการใช้งานบน Windows

- **สคริปต์ใน `scripts/` ต้องเป็น ASCII ล้วน:** อย่าใส่ภาษาไทยใน `.cmd` หรือ `.ps1` เพื่อป้องกันปัญหา code page บน Windows Command Prompt / PowerShell 5.1
- **การตั้งพอร์ตฐานข้อมูล:** หากพบ `password authentication failed` ให้ตรวจพอร์ตใน `.env` (PostgreSQL 17 ใช้ `5433`, PostgreSQL 18 ใช้ `5432`)
- **การล้างข้อมูล:** ห้ามใช้คำสั่ง SQL `DELETE FROM attendance` โดยตรง (ถูกบล็อกโดย Trigger BR4) ให้ใช้ `manage.py wipe_data --confirm <db_name>` แทน
