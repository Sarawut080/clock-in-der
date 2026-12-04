# ADR-001: Refactor สู่ 2-Layer Django 5.2 MVT (`timeinout` + 4 Apps)

## Status
Accepted

## Date
2026-12-04

## Context
ระบบ `clock-in-der` เดิมพัฒนาด้วย FastAPI + raw SQL (`psycopg`) + ไฟล์ HTML เปล่าที่เรียก JSON API 9 เส้นทาง และเก็บ Session/Throttle ไว้ในหน่วยความจำ RAM ทำให้พบข้อจำกัดหลายด้าน:
- Session หายทุกครั้งที่รีสตาร์ตเซิร์ฟเวอร์ และไม่มี Lock ป้องกัน Race Condition ภายใต้ multi-thread
- ไม่มีระบบ Migration มาตรฐานและไม่มีหน้า Admin สำหรับจัดการข้อมูล
- โจทย์การสอนและการบำรุงรักษาระยะยาวต้องการสถาปัตยกรรม **Django MVT** ที่แยก **Project Level** และ **App Level** ชัดเจน ดูแลง่าย และอธิบายโครงสร้างให้นักศึกษาเข้าใจได้ทันที

## Decision
ย้ายระบบทั้งหมดมาใช้ **Django 5.2** โดยสร้างโครงสร้างด้วยคำสั่งมาตรฐาน `django-admin startproject timeinout .` และ `manage.py startapp` แบ่งเป็น 2 เลเยอร์ชัดเจน:
1. **Layer 1 (Project Level):** `timeinout/` เก็บ `settings.py`, root `urls.py`, `wsgi.py`, `asgi.py`
2. **Layer 2 (App Level):** แยก 4 แอปตามโดเมน (`core`, `accounts`, `attendance`, `reports`) โดยทุกแอปมีโครงสร้าง MVT คงเส้นคงวา (`models.py`, `views.py`, `urls.py`, `admin.py`, `apps.py`, `migrations/`, `templates/<app>/`, `tests.py`)

และใช้ **Server-Rendered Django Templates + Django Forms + DB-Backed Sessions** พร้อมคง Use Case เดิม (พนักงานที่ล็อกอินแล้วสามารถใช้งานทั้งหน้าลงเวลาและหน้าแดชบอร์ดได้)

## Alternatives Considered

### คง FastAPI + Client-Side SPA เดิม
- **ข้อดี:** ไม่ต้องรื้อโครงสร้างเดิม
- **ข้อเสีย:** ไม่ตรงตามข้อกำหนด Django MVT, ต้องดูแล Session/CSRF/Admin/Migrations เองทั้งหมด
- **เหตุผลที่ไม่เลือก:** ขัดกับเป้าหมายการ Refactor และเพิ่มภาระการดูแลระยะยาว

### Django MVT แบบแอปเดียว (Monolithic `attendance/` App)
- **ข้อดี:** จำนวนไฟล์น้อยกว่าในช่วงเริ่มต้น
- **ข้อเสีย:** รวมโค้ด Auth, Middleware, Clock-in/out, และ Reports ปนกันในโฟลเดอร์เดียว ทำให้ขยายต่อและใช้อธิบายแนวคิด Modular MVT ได้ยาก
- **เหตุผลที่ไม่เลือก:** การแยก 4 แอปช่วยแยกขอบเขตความรับผิดชอบ (Separation of Concerns) ได้ชัดเจนกว่าและสอดคล้องกับมาตรฐาน Django

## Consequences
- Session ย้ายลงตาราง `django_session` ใน PostgreSQL ทำให้ผู้ใช้ไม่ต้องล็อกอินใหม่เมื่อรีสตาร์ตเซิร์ฟเวอร์
- โค้ดมี CSRF Protection, Django Admin (`/admin/`), และระบบ Migrations ครบวงจร
- JavaScript ฝั่งเบราว์เซอร์ลดลงเหลือเฉพาะส่วน Live Hours Ticker และย่อรูปกล้องด้วย `<canvas>`
- ชุดทดสอบ 63 ข้อ (`pytest-django` + Playwright E2E) ตรวจสอบครอบคลุมทุกชั้น
