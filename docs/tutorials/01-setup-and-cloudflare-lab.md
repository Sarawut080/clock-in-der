# บทปฏิบัติการที่ 1: ติดตั้งระบบลงเวลา (Django MVT) จนเปิดใช้งานบนมือถือผ่าน Cloudflare Tunnel

**กลุ่มเป้าหมาย:** นักศึกษาและผู้เริ่มต้นฝึกติดตั้งระบบเว็บ Django + PostgreSQL  
**สิ่งที่คุณจะได้เมื่อทำจบ:** เว็บแอปพลิเคชัน `clock-in-der` ที่เชื่อมฐานข้อมูล PostgreSQL จริง รันบนเครื่องของคุณ และเปิดใช้งานจากมือถือผ่านลิงก์ HTTPS ของ Cloudflare Tunnel ได้

---

## สิ่งที่ต้องมีก่อนเริ่ม (Prerequisites)

1. **Git** (`git --version`)
2. **Python 3.12** (`python --version`)
3. **PostgreSQL 17** ติดตั้งและเปิดเซอร์วิสแล้ว (จำพอร์ตที่ใช้ไว้ เช่น `5432` หรือ `5433` และรหัสผ่านของ user `postgres`)
4. **อินเทอร์เน็ต** สำหรับดาวน์โหลดแพ็กเกจ Python และสร้าง Cloudflare Quick Tunnel

---

## ขั้นที่ 1: โคลนโค้ดและสร้าง Virtual Environment

เปิด **PowerShell** ในโฟลเดอร์ที่ต้องการเก็บงาน แล้วรันทีละคำสั่ง:

```powershell
git clone https://github.com/Sarawut080/clock-in-der.git
cd clock-in-der
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
```

> **ตรวจสอบผล:** ไม่มีข้อความ `ERROR` และมีโฟลเดอร์ `.venv` ถูกสร้างขึ้นในโปรเจกต์

---

## ขั้นที่ 2: สร้างฐานข้อมูล PostgreSQL และตั้งค่า `.env`

1. สร้างผู้ใช้ `clockin` และฐานข้อมูล `clockin` + `clockin_test` ด้วยสคริปต์ที่เตรียมไว้ (ปรับพอร์ต `-p` ให้ตรงกับเครื่องของคุณ เช่น `5432` หรือ `5433`):
   ```powershell
   & "C:\Program Files\PostgreSQL\17\bin\psql.exe" -p 5433 -U postgres -f db\00_setup.sql
   ```
2. คัดลอกไฟล์ตัวอย่าง `.env.example` มาเป็น `.env`:
   ```powershell
   copy .env.example .env
   ```
3. เปิดไฟล์ `.env` แล้วแก้ไขค่า `DATABASE_URL` และ `TEST_DATABASE_URL` ให้ตรงกับรหัสผ่านและพอร์ต PostgreSQL ของเครื่องคุณ (ห้าม commit ไฟล์ `.env` ขึ้น Git):
   ```dotenv
   DATABASE_URL=postgresql://clockin:รหัสผ่านของคุณ@localhost:5433/clockin
   TEST_DATABASE_URL=postgresql://clockin:รหัสผ่านของคุณ@localhost:5433/clockin_test
   ```

---

## ขั้นที่ 3: รัน Migration และเติมข้อมูลเดโม

สร้างตาราง (`employees`, `attendance`, `django_session` และตารางระบบของ Django) พร้อม Trigger ป้องกันการแก้ไขประวัติย้อนหลัง:

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo
```

> **ตรวจสอบผล:**
> - `manage.py check` แสดง `System check identified no issues (0 silenced).`
> - `seed_demo` เติมพนักงานตัวอย่าง 5 คน (เปิดใช้งาน 4 คน, ปิดใช้งาน 1 คน) โดยทุกคนใช้ PIN `123456`

---

## ขั้นที่ 4: สตาร์ตเซิร์ฟเวอร์ Django

รันเซิร์ฟเวอร์ในหน้าต่าง PowerShell เดิม (เปิดค้างไว้ห้ามปิด):

```powershell
.\.venv\Scripts\python.exe manage.py runserver 0.0.0.0:8000
```

ลองเปิดเบราว์เซอร์ในเครื่องคอมพิวเตอร์ไปที่ `http://127.0.0.1:8000/login/` เพื่อยืนยันว่าหน้าเข้าสู่ระบบแสดงผลได้ปกติ

---

## ขั้นที่ 5: เปิดลิงก์ HTTPS สำหรับมือถือด้วย Cloudflare Quick Tunnel

เปิด **หน้าต่าง PowerShell ใหม่** (หน้าต่างที่ 2):

1. ติดตั้ง `cloudflared` (ทำครั้งแรกครั้งเดียว):
   ```powershell
   winget install --id Cloudflare.cloudflared -e --accept-source-agreements --accept-package-agreements
   ```
2. เปิด Tunnel ชี้มาที่พอร์ต `8000` (ใช้ `--protocol http2` เพื่อให้เชื่อมต่อผ่านเครือข่ายมหาวิทยาลัย/ออฟฟิศที่บล็อก UDP ได้เสถียร):
   ```powershell
   cloudflared tunnel --protocol http2 --url http://127.0.0.1:8000
   ```
3. มองหาลิงก์ในกรอบข้อความที่หน้าจอ เช่น:
   ```text
   https://<random-words>.trycloudflare.com
   ```
4. นำลิงก์นั้นเติม `/login/` ต่อท้าย แล้วเปิดบนเบราว์เซอร์มือถือ (4G/5G/Wi-Fi ใดก็ได้)

> **หมายเหตุ:** ใน `timeinout/settings.py` ตั้งค่า `CSRF_TRUSTED_ORIGINS = ["https://*.trycloudflare.com"]` และ `SECURE_PROXY_SSL_HEADER` ไว้ให้เรียบร้อยแล้ว จึงกดล็อกอินและส่งรูปถ่ายผ่าน HTTPS ได้ทันทีไม่ติด CSRF 403

---

## ขั้นที่ 6: ทดสอบการใช้งานบนมือถือ

1. เลือกชื่อ **`สมชาย ใจดี`** หรือ **`สมหญิง รักงาน`** กรอก PIN **`123456`** แล้วกดเข้าสู่ระบบ
2. ทดลองกด **บันทึกเข้างาน** → ถ่ายรูปเซลฟี่ → กดยืนยัน → สังเกตแถบชั่วโมงทำงาน 8 ช่อง (`.tape`) และตัวเลขที่เริ่มนับเวลาทำงาน
3. กดปุ่ม **ไปหน้าแดชบอร์ด** (`/boss/`) → ทดลองกรองช่วงเวลาและกดดูรูปถ่ายประกอบการลงเวลา
4. กด **ออกจากระบบ**

---

## ขั้นต่อไป

- ต้องการเข้าใจว่าโค้ดแบ่ง 2 เลเยอร์ (`timeinout/` + 4 Apps) อย่างไร → อ่าน [explanation/architecture.md](../explanation/architecture.md)
- ต้องการรีเซ็ต PIN, ล้างข้อมูลเดโม หรือรันชุดทดสอบอัตโนมัติ → อ่าน [how-to/manage-users-and-tests.md](../how-to/manage-users-and-tests.md)
