# ADR-002: ใช้ PostgreSQL 17 เป็นฐานข้อมูลหลักพร้อม Append-Only Trigger (BR4)

## Status
Accepted

## Date
2026-12-04

## Context
ระบบบันทึกเวลาเข้า-ออกงานต้องการความถูกต้องของข้อมูลสูง (ACID) โดยเฉพาะประเด็นสำคัญ 3 ข้อ:
1. ป้องกันการกดลงเวลาพร้อมกันหลายคำขอ (Concurrency) ด้วย Row-Level Locking (`SELECT ... FOR UPDATE`)
2. ป้องกันการลงทะเบียนชื่อพนักงานซ้ำแม้เว้นวรรคหรือสะกดตัวพิมพ์เล็ก/ใหญ่ต่างกัน
3. ป้องกันการแก้ไขหรือลบประวัติการลงเวลาย้อนหลัง (**กฎธุรกิจ BR4: Append-Only**) แม้จะเข้าถึงฐานข้อมูลโดยตรง

## Decision
ใช้ **PostgreSQL 17** (`psycopg` 3) เป็นฐานข้อมูลเพียงตัวเดียวทั้งใน Development, Test (`clockin_test`), และ Production (`clockin`) พร้อมบังคับข้อกำหนดระดับฐานข้อมูลผ่าน Django Migrations:
- `accounts/migrations/0002_pg_constraints.py`: สร้าง Functional Unique Index `idx_employees_name`
- `attendance/migrations/0002_pg_trigger.py`: สร้าง Trigger `attendance_no_update_delete` (`BEFORE UPDATE OR DELETE ON attendance`)

## Alternatives Considered

### SQLite สำหรับพัฒนา + PostgreSQL สำหรับ Production
- **ข้อดี:** เริ่มต้นรันบนเครื่องได้โดยไม่ต้องติดตั้ง PostgreSQL
- **ข้อเสีย:** SQLite ไม่รองรับ `SELECT ... FOR UPDATE` และ Syntax ของ Functional Index / Trigger ต่างจาก PostgreSQL ทำให้เกิดความต่างระหว่าง Test กับ Production
- **เหตุผลที่ไม่เลือก:** การใช้ PostgreSQL เหมือนกันทุกสภาพแวดล้อมช่วยรับประกันว่าชุดทดสอบตรวจสอบ Trigger และ Concurrency จริง

### MySQL / MariaDB
- **ข้อดี:** แพร่หลายและรองรับ Django ORM
- **ข้อเสีย:** การจัดการ Timezone (`Asia/Bangkok`) และ Functional Index / Trigger ต้องเขียนแยกต่างหากจากสคริปต์ `db/00_setup.sql` และ `scripts/backup.ps1` ที่มีอยู่แล้ว
- **เหตุผลที่ไม่เลือก:** PostgreSQL เป็นตัวเลือกหลักที่ Django แนะนำและมีสคริปต์สำรองข้อมูล (`pg_dump`/`pg_restore`) พร้อมใช้งานแล้ว

## Consequences
- ผู้พัฒนาและนักศึกษาต้องติดตั้ง PostgreSQL 17 และตั้งค่า `DATABASE_URL` ใน `.env` ก่อนรันระบบ
- กฎห้ามแก้ไข/ลบประวัติลงเวลา (BR4) ถูกบังคับใช้จริงในระดับฐานข้อมูลและใน Django Admin (`AttendanceAdmin` แบบอ่านอย่างเดียว)
- `pytest-django` ทดสอบการทำงานของ Trigger และ Unique Index บน `clockin_test` ได้จริงทุกครั้งที่รันเทสต์
