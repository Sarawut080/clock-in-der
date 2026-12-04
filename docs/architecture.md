# สถาปัตยกรรมระบบบันทึกเวลาเข้า-ออกงาน (Clock-in-der — Pure Django 5.2 MVT + PostgreSQL 17)

เอกสารนี้สรุปสถาปัตยกรรมของระบบบันทึกเวลาเข้า-ออกงานบนเครือข่ายภายในสำนักงาน (On-Premise LAN) ที่พัฒนาด้วย **Django 5.2 (2-Layer Modular MVT Pattern)** ทำงานร่วมกับ **Waitress WSGI Server (`timeinout.wsgi:application`)** และฐานข้อมูลเชิงสัมพันธ์ **PostgreSQL 17**

---

## 1. สถาปัตยกรรมแบบ 3-Tier (3-Tier System Architecture)

ระบบแบ่งชั้นความรับผิดชอบออกเป็น 3 ชั้นอย่างชัดเจน เพื่อความง่ายในการบำรุงรักษา ความปลอดภัย และการทำงานแบบออฟไลน์ภายใน LAN (รวมถึงการ Self-Host ฟอนต์ `IBM Plex Sans Thai` ใน `core/static/core/fonts/` โดยไม่ต้องพึ่งพาอินเทอร์เน็ต)

```mermaid
flowchart TD
    subgraph T1["Tier 1: Presentation Tier (Client Browsers over Office LAN)"]
        W["Mobile Browser (Worker)\nบันทึกเข้า-ออกงาน, ถ่ายรูป Selfie\nCanvas 1280px JPEG Resize & EXIF Strip"]
        B["Desktop / Mobile Browser (Boss)\nแดชบอร์ดสรุปสถานะ, กรองช่วงวัน/พนักงาน\nตรวจดูรูปถ่ายประกอบ"]
        A["Admin Browser & Health Probe\nDjango Admin (/admin/) & Health (/health/)"]
    end

    subgraph T2["Tier 2: Application Tier (Windows Server — Waitress WSGI + Django 5.2)"]
        WSGI["Waitress WSGI Server\ntimeinout.wsgi:application (0.0.0.0:8000)"]
        MW["Middleware Pipeline (core/middleware.py)\nSecurityHeadersMiddleware (CSP/No-Store),\nMaxUploadSizeMiddleware (10MB), CSRF, Session"]
        URLS["Project URL Dispatcher\ntimeinout/urls.py"]
        APPS["4 Modular Django MVT Apps\ncore | accounts | attendance | reports\nViews, Forms, Decorators, Services, DTL Templates"]
        ORM["Django ORM & QuerySets\naccounts.models.Employee & attendance.models.Attendance"]
    end

    subgraph T3["Tier 3: Data Tier (Persistent Storage)"]
        PG[("PostgreSQL 17 (127.0.0.1:5433)\nTables: employees, attendance, django_session\nConstraints, Functional Index, Append-Only Trigger")]
        FS[("Local Filesystem (uploads/)\nรูปถ่ายยืนยันตัวตน JPEG/PNG/WebP/HEIC\nเข้าถึงผ่าน Authorized Photo View เท่านั้น")]
    end

    W -->|"HTTP/LAN (HTML + JSON + Multipart)"| WSGI
    B -->|"HTTP/LAN (HTML GET/POST)"| WSGI
    A -->|"HTTP/LAN"| WSGI

    WSGI --> MW --> URLS --> APPS
    APPS --> ORM
    ORM -->|"psycopg 3 (Asia/Bangkok)"| PG
    APPS -->|"PhotoStorage: Magic-Byte Check & Atomic Save"| FS
```

### จุดเด่นด้านความปลอดภัยและเสถียรภาพในแต่ละชั้น
- **Presentation Tier**: ใช้ Progressive Enhancement — หน้า Login, Register, และ Boss Dashboard ทำงานแบบ Server-Rendered HTML เต็มรูปแบบ (ไม่ต้องพึ่ง SPA/API แยก) ส่วนหน้า Worker ใช้ JavaScript (`attendance/static/attendance/js/worker.js`) เฉพาะส่วนที่จำเป็นจริง เช่น ย่อรูปผ่าน Canvas (1280px JPEG + ล้างพิกัด EXIF) และนับชั่วโมงสดทุก 10 วินาทีโดยอ้างอิงเวลาจากเซิร์ฟเวอร์ (ไม่เชื่อนาฬิกามือถือ)
- **Application Tier**: ใช้ Django Database-Backed Sessions (`HttpOnly`, `SameSite=Lax`, อายุ 30 วัน), ป้องกัน CSRF ทุก POST request, ตรวจ RBAC (`@employee_login_required`, `@boss_required`, `@anonymous_only`) และบังคับ Security Headers (`Content-Security-Policy`, `Cache-Control: no-store`, `X-Content-Type-Options: nosniff`)
- **Data Tier**: บังคับกฎความถูกต้องของข้อมูลระดับฐานข้อมูล (Database-Level Integrity) ด้วย `CheckConstraint`, Functional Unique Index ป้องกันชื่อพนักงานซ้ำ (`accounts/migrations/0002_pg_constraints.py`) และ Trigger ห้าม `UPDATE`/`DELETE` ข้อมูลการลงเวลา (`attendance/migrations/0002_pg_trigger.py`)

---

## 2. สถาปัตยกรรม Django MVT แบบ 2 ชั้น (2-Layer Django MVT Architecture)

โค้ดเบสถูกจัดโครงสร้างตามมาตรฐาน Django แบบ **2 ชั้น (2-Layer Modular MVT)** แยกส่วนตั้งค่าระดับโปรเจกต์ออกจากโดเมนธุรกิจที่แบ่งเป็น 4 แอปพลิเคชันขนาดกะทัดรัดที่มีโครงสร้างสม่ำเสมอกัน (Uniform MVT Apps)

```mermaid
flowchart TD
    subgraph L1["Layer 1: Project Level (timeinout/)"]
        SET["timeinout/settings.py\nPostgreSQL, Asia/Bangkok, Sessions, Static, Middleware"]
        RURL["timeinout/urls.py\nRoot URLconf (/admin/ + include 4 apps)"]
        WSGI_APP["timeinout/wsgi.py & asgi.py\nEntrypoint: timeinout.wsgi:application"]
    end

    subgraph L2["Layer 2: App Level (4 Uniform MVT Apps)"]
        CORE["core/\nShared Infrastructure\nMiddleware, Exceptions, Utils, /health/, 403\nbase.html, style.css, IBM Plex Sans Thai\nCommands: seed_demo, wipe_data"]
        ACC["accounts/\nIdentity, Auth & RBAC\nModel: Employee (+ 0002_pg_constraints)\nPinHasher, AuthThrottle, AuthService\nDecorators, Login/Register Forms & Views\nCommand: reset_pin"]
        ATT["attendance/\nCore Clocking Domain\nModel: Attendance (+ 0002_pg_trigger BR4)\nPhotoStorage, AttendanceSummarizer, ClockService\nViews: /, /clock/, /me/today/, /photos/\nworker.html + worker.js"]
        REP["reports/\nBoss Dashboard & Analytics\nReportService, BossFilterForm\nView: /boss/\nboss.html + boss.js"]
    end

    RURL --> CORE
    RURL --> ACC
    RURL --> ATT
    RURL --> REP

    ACC -->|"uses middleware/utils/base.html"| CORE
    ATT -->|"uses Employee FK & decorators"| ACC
    ATT -->|"uses exceptions/utils/base.html"| CORE
    REP -->|"queries Attendance & AttendanceSummarizer"| ATT
    REP -->|"uses @boss_required & Employee"| ACC
    REP -->|"uses utils/base.html"| CORE
```

### ตารางสรุปความรับผิดชอบของแต่ละชั้นและแต่ละแอป (Layer & App Responsibility Matrix)

| ชั้น (Layer) | แพ็กเกจ / แอป | หน้าที่หลัก | Models & Migrations | Services / Middleware / Commands | URLs & Templates / Static |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Layer 1: Project Level** | `timeinout/` | ตั้งค่าระดับโปรเจกต์, Root URLconf, WSGI/ASGI Entrypoint | — | `settings.py`, `urls.py`, `wsgi.py` (`timeinout.wsgi:application`), `asgi.py` | `/admin/` + รวม `urls.py` จากทั้ง 4 แอป |
| **Layer 2: App Level** | `core/` | โครงสร้างพื้นฐานกลาง, ความปลอดภัย HTTP, ธีมและฟอนต์ออฟไลน์, Health Check | ไม่มี Model เฉพาะ | `SecurityHeadersMiddleware`, `MaxUploadSizeMiddleware`, `exceptions.py`, `utils.py`, `seed_demo`, `wipe_data` | `/health/` · `core/base.html`, `core/403.html` · `core/css/style.css`, `core/fonts/` |
| **Layer 2: App Level** | `accounts/` | บัญชีพนักงาน, การยืนยันตัวตน (PIN), ป้องกัน Brute-force และ RBAC | `Employee` (`employees`) + `0002_pg_constraints.py` (`idx_employees_name`) | `PinHasher`, `AuthThrottle`, `AuthService`, `decorators.py` (`@employee_login_required`, `@boss_required`, `@anonymous_only`), `LoginForm`, `RegisterForm`, `reset_pin` | `/login/`, `/register/`, `/logout/` · `accounts/login.html`, `accounts/register.html` |
| **Layer 2: App Level** | `attendance/` | การลงเวลาเข้า-ออกงาน, ตรวจและเก็บรูปถ่าย, สรุปชั่วโมงรายวัน, เสิร์ฟรูปตามสิทธิ์ | `Attendance` (`attendance`) + `0002_pg_trigger.py` (`attendance_no_update_delete` BR4) | `PhotoStorage`, `AttendanceSummarizer`, `DaySummary`, `ClockService`, `ClockForm` | `/`, `/clock/`, `/me/today/`, `/photos/<filename>/` · `attendance/worker.html` · `attendance/js/worker.js` |
| **Layer 2: App Level** | `reports/` | แดชบอร์ดหัวหน้างาน, กรองช่วงวันที่/พนักงาน, สรุป KPI 3 สถานะ | ใช้ `Employee` และ `Attendance` (ไม่มีตารางเพิ่ม) | `ReportService`, `BossFilterForm` | `/boss/` · `reports/boss.html` · `reports/js/boss.js` |

---

## 3. วงจรการทำงานแบบ Django MVT (Model-View-Template Lifecycle)

แผนภาพด้านล่างแสดงลำดับการทำงานจริงของระบบใน 2 กรณีหลัก ได้แก่ (A) หัวหน้างานเปิดดูแดชบอร์ดผ่านแอป `reports` (Pure Server-Rendered MVT) และ (B) พนักงานบันทึกเวลาเข้า-ออกงานพร้อมรูปถ่ายผ่านแอป `attendance` (Atomic Transaction + Concurrency Lock)

```mermaid
sequenceDiagram
    actor User as ผู้ใช้งาน (Browser)
    participant WSGI as Waitress + core.middleware
    participant URL as timeinout/urls.py
    participant View as App View + Decorators + Forms
    participant Service as App Service Layer
    participant Model as Django ORM (PostgreSQL)
    participant Template as Django Template (DTL)

    Note over User,Template: กรณี A: หัวหน้างานเปิดหน้าแดชบอร์ด (GET /boss/?period=today -> reports app)
    User->>WSGI: HTTP GET /boss/?period=today (Session Cookie)
    WSGI->>URL: ตรวจ Session + SecurityHeadersMiddleware
    URL->>View: reports.views.boss_dashboard_view(request)
    View->>View: accounts.decorators.@boss_required (ไม่ใช่ boss -> core/403.html)
    View->>View: reports.forms.BossFilterForm(request.GET).is_valid()
    View->>Service: reports.services.ReportService.get_report(date_from, date_to, employee_id)
    Service->>Model: Attendance.objects.select_related("employee").filter(...)
    Model-->>Service: QuerySet (Single Query, Zero N+1)
    Service-->>View: rows (เรียง INCOMPLETE -> SHORT -> OK), kpi counts
    View->>Template: render(request, "reports/boss.html", context)
    Template-->>WSGI: HTML Response (สืบทอด core/base.html + KPI + ตาราง + ปุ่มดูรูป)
    WSGI-->>User: 200 OK (HTML พร้อมแสดงผลทันที)

    Note over User,Template: กรณี B: พนักงานกดยืนยันบันทึกเวลาพร้อมรูปถ่าย (POST /clock/ -> attendance app)
    User->>WSGI: HTTP POST /clock/ (CSRF Token + Multipart Photo)
    WSGI->>URL: ตรวจ CSRF Token + MaxUploadSizeMiddleware (<= 10MB)
    URL->>View: attendance.views.clock_submit_view(request)
    View->>View: @employee_login_required + attendance.forms.ClockForm validation
    View->>Service: attendance.services.ClockService.clock(employee, action_type, photo)
    Service->>Service: PhotoStorage.save() ตรวจ Magic Bytes + เขียนไฟล์ลง uploads/
    Service->>Model: transaction.atomic() + Employee.objects.select_for_update()
    Model->>Model: ตรวจสิทธิ์วันละ 1 รอบ (in -> out) ด้วยเวลา server_now เดียว
    Model-->>Service: INSERT INTO attendance (ผ่าน CheckConstraint)
    Service-->>View: Attendance record (ถ้า DB error -> ลบไฟล์รูปทิ้งทันที)
    View-->>WSGI: 200 JSON (type, recorded_at) หรือ Redirect
    WSGI-->>User: อัปเดตหน้าจอแสดงเวลาที่บันทึกสำเร็จ
```

---

## 4. แผนภาพความสัมพันธ์ของข้อมูล (Entity-Relationship Diagram)

โครงสร้างฐานข้อมูลใน PostgreSQL 17 ถูกออกแบบให้เรียบง่าย รัดกุม และรักษาความถูกต้องของข้อมูลในระดับ RDBMS โดยตรง โดยตาราง `employees` อยู่ภายใต้แอป `accounts` และตาราง `attendance` อยู่ภายใต้แอป `attendance`

```mermaid
erDiagram
    EMPLOYEES {
        bigint id PK "Auto-increment Primary Key (app: accounts)"
        text name UK "ชื่อ-นามสกุล (Unique ผ่าน Functional Index)"
        varchar role "worker | boss (default: worker)"
        boolean is_active "สถานะการใช้งาน (default: true)"
        text pin_hash "PBKDF2-HMAC-SHA256 200,000 rounds (nullable)"
        timestamptz created_at "วันเวลาที่สร้างบัญชี (Asia/Bangkok)"
    }

    ATTENDANCE {
        bigint id PK "Auto-increment Primary Key (app: attendance)"
        bigint employee_id FK "ON DELETE PROTECT -> employees.id"
        varchar type "CHECK (type IN ('in', 'out'))"
        timestamptz recorded_at "เวลาบันทึกจากเซิร์ฟเวอร์ (Asia/Bangkok)"
        text photo_path "ชื่อไฟล์รูปใน uploads/"
        text note "หมายเหตุเพิ่มเติม (nullable)"
    }

    DJANGO_SESSION {
        varchar session_key PK "Session Key (40 chars)"
        text session_data "Encrypted/Signed Session Payload (employee_id)"
        timestamptz expire_date "วันหมดอายุ (TTL 30 วัน)"
    }

    EMPLOYEES ||--o{ ATTENDANCE : "has_many (ON DELETE PROTECT)"
    EMPLOYEES ||--o{ DJANGO_SESSION : "authenticated_via (logical)"
```

### กฎความสมบูรณ์ของข้อมูลระดับฐานข้อมูล (Database-Level Integrity)
1. **Functional Unique Index (`idx_employees_name` — `accounts/migrations/0002_pg_constraints.py`)**:
   ```sql
   CREATE UNIQUE INDEX IF NOT EXISTS idx_employees_name
   ON employees (lower(regexp_replace(btrim(name), '\s+', ' ', 'g')));
   ```
   ป้องกันการลงทะเบียนชื่อซ้ำแม้จะพิมพ์เว้นวรรคเกินหรือตัวพิมพ์เล็ก-ใหญ่ต่างกัน
2. **Append-Only Audit Trail Trigger (`attendance_no_update_delete` — `attendance/migrations/0002_pg_trigger.py`, BR4)**:
   Trigger ระดับ `BEFORE UPDATE OR DELETE ON attendance` ใน PostgreSQL ป้องกันการแก้ไขหรือลบประวัติการเข้า-ออกงานย้อนหลัง แม้กระทั่งจากฝั่งแอปพลิเคชันหรือหน้า Django Admin (ซึ่งปิด `has_change_permission` และ `has_delete_permission` ควบคู่กันใน `attendance/admin.py`)
3. **Referential Integrity (`ON DELETE PROTECT`)**:
   ห้ามลบข้อมูลพนักงานที่มีประวัติการลงเวลาอยู่แล้ว เพื่อไม่ให้ข้อมูลย้อนหลังสูญหาย ใช้การปิด `is_active = False` แทน
4. **Composite & Time Indexes**:
   สร้าง Index บน `(employee_id, recorded_at)` และ `(recorded_at)` ในแอป `attendance` เพื่อรองรับการคำนวณรายงานรายวันและช่วงเวลาสูงสุด 365 วันอย่างรวดเร็ว

---

## 5. การเปรียบเทียบและเหตุผลในการเลือกใช้ RDBMS (RDBMS Comparison)

ตารางเปรียบเทียบระบบจัดการฐานข้อมูลเชิงสัมพันธ์ (RDBMS) ที่พิจารณาสำหรับระบบบันทึกเวลาเข้า-ออกงานภายในองค์กร

| เกณฑ์การพิจารณา | PostgreSQL 17 (ที่เลือกใช้) | MySQL 8 / MariaDB | SQLite 3 |
| :--- | :--- | :--- | :--- |
| **Concurrency & Row Locking** | รองรับ MVCC เต็มรูปแบบและ `SELECT ... FOR UPDATE` ระดับแถว (Row-level) ป้องกันการกดลงเวลาซ้ำพร้อมกันได้อย่างแม่นยำ | รองรับ MVCC และ Row-level locking ผ่าน InnoDB | ล็อกทั้งไฟล์ฐานข้อมูล (Database-level write lock) เกิด `database is locked` เมื่อพนักงานหลายคนลงเวลาพร้อมกันช่วง 08:00 น. |
| **Functional Unique Index** | รองรับ Expression/Functional Index โดยตรง (`lower(regexp_replace(btrim(name), ...))`) ป้องกันชื่อซ้ำระดับ DB | ต้องสร้าง Generated Column เพิ่มเติมจึงจะทำดัชนีจากนิพจน์ที่ซับซ้อนได้ | รองรับจำกัด ไม่มีฟังก์ชัน `regexp_replace` ในตัว |
| **Timezone Handling (`TIMESTAMPTZ`)** | เก็บและแปลงเขตเวลา `Asia/Bangkok` (`+07:00`) ได้แม่นยำตามมาตรฐาน SQL ไม่สับสนเรื่องวันข้ามเที่ยงคืน | `DATETIME` ไม่เก็บ timezone ส่วน `TIMESTAMP` มีข้อจำกัดช่วงปี (2038 ในบางรุ่น) | ไม่มีชนิดข้อมูลวันเวลาแท้จริง เก็บเป็น `TEXT` ทำให้คำนวณ/เปรียบเทียบเขตเวลาเสี่ยงผิดพลาด |
| **Append-Only Trigger & Constraints** | รองรับ PL/pgSQL Trigger (`BEFORE UPDATE OR DELETE`) และ `CHECK` constraint ที่เข้มงวดและเชื่อถือได้ | รองรับ Trigger แต่ไวยากรณ์และการจัดการ Error (`SIGNAL`) ซับซ้อนกว่า | รองรับพื้นฐาน แต่การบังคับใช้ Foreign Key ต้องเปิด `PRAGMA foreign_keys = ON` ทุก connection |
| **ความเข้ากันได้กับ Django 5.x** | ฐานข้อมูลอันดับ 1 ของระบบนิเวศ Django รองรับ `psycopg` 3, `CheckConstraint`, `UniqueConstraint` และ Migration ครบถ้วน | รองรับดี แต่ต้องระวังเรื่อง `utf8mb4` collation และ `STRICT_TRANS_TABLES` | เหมาะสำหรับการพัฒนา/ทดสอบเท่านั้น ไม่แนะนำสำหรับ Production แบบ Multi-user |
| **การสำรองข้อมูล (Backup)** | ใช้ `pg_dump` สำรองข้อมูลแบบ Online Consistent Snapshot ได้โดยไม่ต้องหยุดเซิร์ฟเวอร์ | ใช้ `mysqldump` ได้ | ต้องระวัง WAL checkpoint หากคัดลอกไฟล์ขณะมีการเขียนข้อมูล |

### สรุปเหตุผลที่เลือก PostgreSQL 17
ระบบบันทึกเวลาเข้า-ออกงานมีช่วงเวลาที่ผู้ใช้ส่งคำขอพร้อมกันสูง (Peak Concurrency ช่วงเข้างานและเลิกงาน), ต้องการความถูกต้องของเวลาตามเขตเวลาประเทศไทย (`Asia/Bangkok`), และต้องการกลไกป้องกันการแก้ไขข้อมูลย้อนหลัง (Append-Only Trigger) รวมถึงการป้องกันชื่อซ้ำด้วย Functional Index ซึ่ง **PostgreSQL 17** ตอบโจทย์ครบทุกข้อและทำงานร่วมกับ **Django 5.2 ORM** ได้อย่างมีประสิทธิภาพสูงสุด
