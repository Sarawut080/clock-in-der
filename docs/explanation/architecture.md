# สถาปัตยกรรมระบบ (3-Tier & 2-Layer Django MVT)

เอกสารนี้อธิบายภาพรวมสถาปัตยกรรมของระบบ `clock-in-der` (`timeinout`) เพื่อให้ผู้เรียนเข้าใจการแบ่งชั้นระบบ (3-Tier Architecture) และการแยกโครงสร้าง Django เป็น **2 เลเยอร์ (Project Level + App Level)**

---

## 1. สถาปัตยกรรม 3 ชั้นหลัก (3-Tier Architecture)

```mermaid
flowchart LR
    subgraph Client["1. Client Tier (Web / Mobile Browser)"]
        B["Browser (Desktop / Mobile)<br/>HTML Forms + Progressive JS (Live Ticker & Canvas Resize)"]
    end

    subgraph App["2. Application Tier (Waitress WSGI + Django 5.2 MVT)"]
        MW["Middleware (core/middleware.py)<br/>Security Headers / CSP / CSRF / Session / 10MB Upload Limit"]
        URL["Root URL Router (timeinout/urls.py)"]
        APPS["4 Domain Apps (MVT)<br/>core | accounts | attendance | reports"]
        FS["Local Photo Storage (uploads/)"]
    end

    subgraph Data["3. Data Tier (RDBMS Server)"]
        PG[("PostgreSQL 17<br/>Tables: employees, attendance, django_session<br/>Trigger: attendance_no_update_delete (BR4)")]
    end

    B -->|"HTTP / HTTPS (Cloudflare Tunnel)"| MW
    MW --> URL --> APPS
    APPS <-->|"Django ORM (psycopg 3)"| PG
    APPS --> FS
    APPS -->|"Server-Rendered HTML / JSON"| B
```

1. **Client Tier:** ผู้ใช้เข้าถึงระบบผ่านเบราว์เซอร์บนมือถือหรือคอมพิวเตอร์ ใช้ฟอร์ม HTML มาตรฐานร่วมกับ JavaScript เฉพาะส่วนที่จำเป็นจริง (ตัวนับชั่วโมงทำงานสดทุก 10 วินาที และย่อรูปกล้องบนมือถือด้วย `<canvas>` ก่อนอัปโหลด)
2. **Application Tier:** เซิร์ฟเวอร์ WSGI (**Waitress** ใน Production หรือ `runserver` ใน Development) ส่งคำขอเข้า Django Middleware → URL Router → Views/Services → Django ORM → Templates
3. **Data Tier:** **PostgreSQL 17** จัดเก็บข้อมูลพนักงาน (`employees`), บันทึกเวลา (`attendance`), และเซสชัน (`django_session`) อย่างถาวร พร้อม Trigger ป้องกันการแก้ไข/ลบประวัติย้อนหลัง

---

## 2. โครงสร้าง 2 เลเยอร์ของ Django (Project Level → App Level)

โปรเจกต์สร้างด้วยคำสั่งมาตรฐาน `django-admin startproject timeinout .` และ `manage.py startapp` เพื่อแยกหน้าที่อย่างชัดเจน:

```mermaid
flowchart TD
    subgraph L1["Layer 1: Project Level (timeinout/)"]
        M["manage.py"]
        S["timeinout/settings.py<br/>PostgreSQL, INSTALLED_APPS, Sessions, Middleware"]
        U["timeinout/urls.py<br/>Root Router: /admin/ + include 4 apps"]
        W["timeinout/wsgi.py & asgi.py"]
    end

    subgraph L2["Layer 2: App Level (4 Uniform MVT Apps)"]
        CORE["core/<br/>Middleware, ServiceError, Thai utils, /health/<br/>base.html, 403.html, style.css, fonts/<br/>commands: seed_demo, wipe_data"]
        ACC["accounts/<br/>Model: Employee (employees) + idx_employees_name<br/>PinHasher, AuthThrottle, AuthService, Decorators<br/>/login/, /register/, /logout/, EmployeeAdmin, reset_pin"]
        ATT["attendance/<br/>Model: Attendance (attendance) + BR4 trigger<br/>ClockService, PhotoStorage, Summarizer<br/>/, /clock/, /me/today/, /photos/, AttendanceAdmin"]
        REP["reports/<br/>ReportService (select_related, KPIs, 365d limit)<br/>BossFilterForm, /boss/, boss.html, boss.js"]
    end

    U --> CORE
    U --> ACC
    U --> ATT
    U --> REP
    ATT -->|FK Employee| ACC
    REP -->|Queries| ATT
    REP --> ACC
    ACC -.-> CORE
    ATT -.-> CORE
    REP -.-> CORE
```

### เหตุผลที่แยกเป็น 4 แอป (Separation of Concerns)

| แอป | หน้าที่หลัก (Single Responsibility) | ตารางฐานข้อมูลที่รับผิดชอบ |
|---|---|---|
| `core` | โครงสร้างพื้นฐานร่วม (Middleware, Exception, ธีมกลาง, ฟอนต์, `/health/`, คำสั่ง seed/wipe) | — |
| `accounts` | ข้อมูลพนักงาน, การลงทะเบียน/เข้าสู่ระบบด้วย PIN 6 หลัก, ระบบล็อกเมื่อกรอกผิดซ้ำ, Session | `employees` |
| `attendance` | การบันทึกเวลาเข้า-ออกงานวันละ 1 รอบ, ตรวจไฟล์รูปด้วย Magic Bytes, คำนวณชั่วโมงทำงาน | `attendance` |
| `reports` | สรุปรายงานย้อนหลัง (สูงสุด 365 วัน), ตัวชี้วัด KPI 3 สถานะ (`OK`/`SHORT`/`INCOMPLETE`), แดชบอร์ด | *(อ่านจาก `attendance` + `employees`)* |

---

## 3. วงจรการทำงานของคำขอ (MVT Request Lifecycle)

ตัวอย่างเมื่อผู้ใช้กด **บันทึกเข้างานพร้อมรูปถ่าย** (`POST /clock/`):

```mermaid
sequenceDiagram
    participant U as Browser (worker.html + worker.js)
    participant MW as core.middleware
    participant URL as timeinout/urls.py -> attendance/urls.py
    participant V as attendance.views.clock_submit_view
    participant S as attendance.services.ClockService
    participant DB as PostgreSQL (employees, attendance)

    U->>MW: POST /clock/ (FormData: type="in", photo, X-CSRFToken)
    MW->>URL: ตรวจขนาดไฟล์ <= 10MB + CSRF + Session
    URL->>V: จับคู่เส้นทาง "clock"
    V->>S: ClockService.clock(employee_id, "in", bytes)
    S->>DB: BEGIN + SELECT ... FOR UPDATE (employees)
    S->>S: ตรวจ State Machine (None -> in -> out) + Magic Bytes รูป
    S->>DB: INSERT INTO attendance (...) + COMMIT
    S-->>V: Attendance object
    V-->>U: JSON 200 (หรือ Redirect 302) + Security Headers
```

---

## 4. ทำไมจึงใช้ Progressive JS เฉพาะบางจุดใน Pure Django MVT?

หน้าเว็บเกือบทั้งหมด (`login`, `register`, `worker`, `boss`) เรนเดอร์ HTML สำเร็จรูปจากเซิร์ฟเวอร์ด้วย **Django Templates + Django Forms + `{% csrf_token %}`** โดยคง JavaScript ขนาดเล็กไว้เฉพาะ 2 งานที่ HTML ล้วนทำไม่ได้:
1. **`attendance/static/attendance/js/worker.js`:** นับชั่วโมงทำงานสดทุก 10 วินาที, อัปเดตแถบ 8 ช่อง (`.tape`), และย่อรูปกล้องมือถือผ่าน `<canvas>` (สูงสุด 1280px JPEG) เพื่อลดขนาดจาก 2–6 MB เหลือ ~200 KB และตัด EXIF/GPS ก่อนส่ง
2. **`reports/static/reports/js/boss.js`:** สั่ง submit ฟอร์มกรองอัตโนมัติเมื่อเปลี่ยนตัวเลือก, เปิด/ปิดแถวดูรูปถ่าย (accordion), และแสดงข้อความแจ้งเตือนเมื่อไฟล์รูปหายไป
