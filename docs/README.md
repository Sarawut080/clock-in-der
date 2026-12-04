# ศูนย์รวมเอกสารระบบลงเวลาเข้า-ออกงาน (`clock-in-der`)

เอกสารชุดนี้จัดโครงสร้างตามกรอบมาตรฐาน **[Diátaxis](https://diataxis.fr/)** ร่วมกับ **ADR (Architecture Decision Records)** เพื่อให้ผู้เรียนและนักพัฒนาหาข้อมูลที่ต้องการได้ตรงจุด

---

## เริ่มอ่านจากตรงไหนดี?

| เป้าหมายของคุณ | หมวดเอกสาร | ไฟล์ที่แนะนำ |
|---|---|---|
| เพิ่งโคลนโปรเจกต์ อยากติดตั้งจนเปิดลิงก์บนมือถือได้ | **Tutorial** (ลงมือทำทีละขั้น) | [01-setup-and-cloudflare-lab.md](tutorials/01-setup-and-cloudflare-lab.md) |
| ต้องการแก้ปัญหาเฉพาะจุด (รีเซ็ต PIN, ล้างข้อมูล, รันเทสต์) | **How-to Guides** (สูตรสำเร็จแก้ปัญหา) | [manage-users-and-tests.md](how-to/manage-users-and-tests.md) |
| ต้องการเปิดรันใช้งานจริงบน Windows LAN ด้วย Waitress | **How-to Guides** (สูตรสำเร็จติดตั้งจริง) | [deploy-windows-lan.md](how-to/deploy-windows-lan.md) |
| อยากเข้าใจภาพรวม 3-Tier และ Django 2-Layer MVT | **Explanation** (อธิบายแนวคิด) | [architecture.md](explanation/architecture.md) |
| ต้องการเปิดดูตาราง URL, Schema ฐานข้อมูล, `.env`, คำสั่ง CLI | **Reference** (คู่มืออ้างอิง) | [urls-database-and-env.md](reference/urls-database-and-env.md) |
| อยากรู้ว่า *ทำไม* ถึงออกแบบโครงสร้างและฐานข้อมูลแบบนี้ | **Decisions (ADR)** (บันทึกการตัดสินใจ) | [ADR-001](decisions/ADR-001-django-2layer-mvt.md) · [ADR-002](decisions/ADR-002-postgresql-append-only.md) |

---

## แผนผังโฟลเดอร์ `docs/`

```text
docs/
├── README.md                              # สารบัญกลาง (หน้านี้)
├── tutorials/
│   └── 01-setup-and-cloudflare-lab.md     # แลปติดตั้งครบวงจรจนเปิด Cloudflare Tunnel
├── how-to/
│   ├── manage-users-and-tests.md          # จัดการผู้ใช้ ข้อมูล สำรองข้อมูล และรันทดสอบ
│   └── deploy-windows-lan.md              # ติดตั้งรันจริงบน Windows LAN (Waitress WSGI)
├── explanation/
│   └── architecture.md                    # สถาปัตยกรรม 3-Tier และ 2-Layer Django MVT
├── reference/
│   └── urls-database-and-env.md           # ตาราง URLs, ER Diagram, .env, คำสั่ง manage.py
└── decisions/
    ├── ADR-001-django-2layer-mvt.md       # เหตุผลการแยก Project Level + 4 Apps
    └── ADR-002-postgresql-append-only.md  # เหตุผลการใช้ PostgreSQL 17 + Trigger BR4
```
