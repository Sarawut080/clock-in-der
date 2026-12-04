# คู่มือติดตั้งใช้งานจริงบน Windows LAN (Waitress WSGI)

คู่มือสำหรับนำระบบ `clock-in-der` ขึ้นรันใช้งานจริงบนเครื่อง Windows ในวง Wi-Fi/LAN โดยใช้ **Waitress WSGI** แทน `runserver`

---

## 1. ข้อแนะนำเรื่องโฟลเดอร์ติดตั้ง

- ควรวางโปรเจกต์ไว้ในพาธภาษาอังกฤษสั้นๆ ไม่มีเว้นวรรคหรืออักขระพิเศษ เช่น `C:\clock-in-der` เพื่อไม่ให้ Windows Task Scheduler หรือสคริปต์ `.cmd` มีปัญหาเรื่อง quoting

---

## 2. ตั้งค่าไฟล์ `.env` สำหรับ Production

```dotenv
DATABASE_URL=postgresql://clockin:<รหัสผ่านจริง>@localhost:5433/clockin
TEST_DATABASE_URL=postgresql://clockin:<รหัสผ่านจริง>@localhost:5433/clockin_test
DJANGO_SECRET_KEY=<สุ่มสตริงยาวอย่างน้อย 50 ตัวอักษร>
DJANGO_DEBUG=false
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,<IP-เครื่องเซิร์ฟเวอร์>
```

---

## 3. เตรียมฐานข้อมูลและรันด้วย Waitress

1. รัน Migration ให้ครบ:
   ```powershell
   .\.venv\Scripts\python.exe manage.py migrate
   ```
2. สตาร์ตเซิร์ฟเวอร์ผ่านสคริปต์ที่เตรียมไว้ (รัน `waitress-serve --listen=0.0.0.0:%PORT% timeinout.wsgi:application` และเก็บ log ลง `logs\server.log`):
   ```powershell
   set PORT=8000
   scripts\start-server.cmd
   ```
3. ตรวจสอบสถานะเซิร์ฟเวอร์ผ่าน `GET http://127.0.0.1:8000/health/` → ต้องได้ `{"ok": true, "status": "healthy"}`

---

## 4. เปิดพอร์ต Windows Firewall สำหรับมือถือในวง LAN

หากมือถือเชื่อมต่อ Wi-Fi วงเดียวกันแล้วเข้า `http://<IP-เครื่องเซิร์ฟเวอร์>:8000/login/` ไม่ได้ ให้เปิด PowerShell แบบ **Run as Administrator** แล้วรัน:

```powershell
New-NetFirewallRule -DisplayName "TimeInOut Django 8000" -Direction Inbound -Protocol TCP -LocalPort 8000 -Action Allow
```

หา IP ของเครื่องเซิร์ฟเวอร์ได้ด้วยคำสั่ง:

```powershell
Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.IPAddress -notmatch '^127\.|^169\.254\.' } | Select-Object InterfaceAlias, IPAddress
```

---

## 5. แก้ปัญหาที่พบบ่อย (Troubleshooting)

| อาการ | สาเหตุที่เป็นไปได้ | วิธีแก้ |
|---|---|---|
| `manage.py migrate` เชื่อมต่อ DB ไม่ได้ | PostgreSQL service หยุดอยู่ หรือพอร์ตใน `.env` ไม่ตรง (5432 vs 5433) | ตรวจสอบ Service `postgresql-x64-17` และแก้พอร์ตใน `DATABASE_URL` |
| มือถือเปิดลิงก์ Cloudflare Tunnel แล้วกด Login ติด `403 CSRF` | ขาด `https://*.trycloudflare.com` ใน `CSRF_TRUSTED_ORIGINS` | ตรวจสอบ `DJANGO_CSRF_TRUSTED_ORIGINS` ใน `.env` หรือใช้ค่าเริ่มต้นใน `timeinout/settings.py` |
| `cloudflared` ขึ้น `Failed to dial a quic connection` | เครือข่ายบล็อกพอร์ต UDP/QUIC | เพิ่มแฟล็ก `--protocol http2` ในคำสั่ง `cloudflared tunnel` |
| กดลงเวลาซ้ำวันเดิมแล้วขึ้นแจ้งเตือน | เป็นกฎธุรกิจ 1 รอบต่อวัน (เข้างาน → ออกงาน) | ตรวจสอบประวัติวันนี้ในหน้า `/` |
