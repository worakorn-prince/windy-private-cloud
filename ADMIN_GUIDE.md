# คู่มือการดูแลระบบ Windy Private Cloud (ฉบับผู้ดูแลระบบ / Admin)

> คู่มือนี้สำหรับผู้ดูแลระบบ (Admin) ที่ต้องการตั้งค่า แก้ไข ดูแลรักษา และแก้ปัญหา Windy Private Cloud
> ต้องมีสิทธิ์เข้าถึงไฟล์ในเครื่องที่รันเซิร์ฟเวอร์

---

## สารบัญ

1. [โครงสร้างไฟล์ที่ต้องรู้จัก](#1-โครงสร้างไฟล์ที่ต้องรู้จัก)
2. [การตั้งค่าพื้นฐาน](#2-การตั้งค่าพื้นฐาน)
3. [ระดับสมาชิก (Tier System)](#3-ระดับสมาชิก-tier-system)
4. [Admin Dashboard](#4-admin-dashboard)
5. [การจัดการผู้ใช้ (User Management)](#5-การจัดการผู้ใช้-user-management)
6. [การจัดการพื้นที่จัดเก็บ (Quota)](#6-การจัดการพื้นที่จัดเก็บ-quota)
7. [การดู Log และ Monitoring](#7-การดู-log-และ-monitoring)
8. [การสำรองข้อมูล (Backup)](#8-การสำรองข้อมูล-backup)
9. [การกู้คืนระบบ (Recovery)](#9-การกู้คืนระบบ-recovery)
10. [การรันเซิร์ฟเวอร์ในโหมด Production](#10-การรันเซิร์ฟเวอร์ในโหมด-production)
11. [การแก้ไขปัญหาเฉพาะหน้า](#11-การแก้ไขปัญหาเฉพาะหน้า)
12. [การอัปเดตระบบ](#12-การอัปเดตระบบ)
13. [การตั้งค่า HTTPS (SSL)](#13-การตั้งค่า-https-ssl)
14. [Admin Console และ Runtime Settings](#14-admin-console-และ-runtime-settings)

---

## 1. โครงสร้างไฟล์ที่ต้องรู้จัก

```
windy-private-cloud/
│
├── app.py                    # แอปหลัก Flask (Routes, Models, Logic)
├── config.py                 # การตั้งค่าระบบ (สำคัญ!)
├── run.py                    # Entry point สำหรับรัน Flask
├── tray_app.py               # System Tray สำหรับ Windows
├── generate_cert.py           # สร้าง Self-signed SSL Certificate
├── start_server.bat          # Script รันระบบ (Windows) — สร้าง venv อัตโนมัติ
├── requirements.txt          # Python dependencies
├── .venv/                    # Virtual Environment (Python packages ของโปรเจกต์)
├── generate_cert.py           # สร้าง Self-signed SSL Certificate
├── .env                      # Environment variables (SECRET_KEY, USE_HTTPS)
├── .env.example              # ตัวอย่าง .env
│
├── ssl/                      # SSL Certificate (สร้างด้วย generate_cert.py)
│   ├── cert.pem
│   └── key.pem
│
├── activity.log              # Log กิจกรรมของผู้ใช้ (อ่านได้ง่าย)
├── instance/cloud.db         # SQLite Database (ข้อมูล User, File metadata)
│
├── uploads/                  # ไฟล์ที่ผู้ใช้อัปโหลด (แยกตาม User)
│   ├── 1/                    # User ID 1 (Admin)
│   │   ├── images/
│   │   ├── videos/
│   │   ├── audio/
│   │   └── others/
│   ├── 2/                    # User ID 2
│   │   ├── images/
│   │   ├── videos/
│   │   └── others/
│   └── temp/                 # ไฟล์ชั่วคราวระหว่าง Chunk Upload
│
├── thumbnails/               # รูปย่อ (Thumbnail) แยกตาม User
│   ├── 1/
│   │   ├── images/
│   │   └── ...
│   └── 2/
│       ├── images/
│       └── ...
│
├── static/                   # ไฟล์ static (CSS, JS, icons, QR Code)
│   ├── manifest.json         # PWA manifest
│   ├── icons/                # ไอคอน PWA
│   └── connect_qr.png        # QR Code ล่าสุด
│
└── templates/                # HTML Templates (หน้าเว็บ)
    ├── base.html
    ├── login.html
    ├── index.html
    ├── gallery.html
    ├── all_files.html
    ├── search.html
    ├── qr.html
    ├── text_share.html
    ├── recycle_bin.html
    ├── register.html
    ├── forgot_password.html
    ├── setup_phone.html
    ├── change_password.html
    ├── admin_users.html        # จัดการ User
    ├── admin_edit_user.html    # แก้ไข User
    ├── admin_console.html      # Admin Console Dashboard (/admin)
    ├── admin_settings.html     # Runtime Settings (/admin/settings)
    ├── admin_stats.html        # Storage Analytics (/admin/stats)
    ├── admin_logs.html         # Activity Log Viewer (/admin/logs)
    └── share.html              # หน้า Share Link สาธารณะ (/s/<token>)
```

### ไฟล์สำคัญที่ต้องรู้จักเป็นพิเศษ

| ไฟล์ | หน้าที่ | แก้เมื่อไหร่ |
|------|---------|-------------|
| `config.py` | ตั้งค่าระบบ (allowed extensions, thumbnail size) | ปรับขนาดระบบ |
| `app.py` | โลจิกหลักทั้งหมด | แก้บั๊ก หรือเพิ่มฟีเจอร์ |
| `instance/cloud.db` | ฐานข้อมูล SQLite | รีเซ็ตระบบ หรือสำรอง |
| `uploads/` | ไฟล์ผู้ใช้ (แยกตาม User ID) | สำรองข้อมูล |
| `activity.log` | บันทึกกิจกรรม | ตรวจสอบปัญหา |
| `.env` | Secret Key, USE_HTTPS | ตั้งครั้งแรก หรือเปลี่ยน Key |
| `ssl/` | ไฟล์ SSL Certificate (cert.pem, key.pem) | สร้างใหม่ถ้าหมดอายุ |

---

## 2. การตั้งค่าพื้นฐาน

### 2.1 ตั้งค่า Secret Key (สำคัญที่สุด!)

ไฟล์: `.env`

```env
WINDY_SECRET_KEY=your-random-secret-key-here-change-me-now
```

- **ทำครั้งแรกเท่านั้น** อย่าเปลี่ยนบ่อย (ทุก Session ผู้ใช้จะหลุด)
- ถ้าต้องการ Key ใหม่ ให้รันคำสั่ง:
  ```bash
  .venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
  ```
- เอาผลลัพธ์ไปใส่ใน `.env`

### 2.2 ตั้งค่าระบบ (Config)

ไฟล์: `config.py`

```python
class Config:
    # ไม่จำกัดขนาดไฟล์อัปโหลด (quota คุมแทน)
    # MAX_CONTENT_LENGTH ไม่มีแล้ว
    
    # ขนาด Thumbnail
    THUMB_SIZE = (300, 300)
    
    # นามสกุลไฟล์ที่อนุญาติ
    ALLOWED_EXTENSIONS = {
        'images': ['png', 'jpg', 'jpeg', 'gif', 'webp', 'bmp', 'svg'],
        'videos': ['mp4', 'mov', 'avi', 'mkv', 'webm', 'flv', 'wmv'],
        'others': []
    }
```

> ⚠️ **Quota ไม่ได้อยู่ใน `config.py` อีกต่อไป** แต่คำนวณจาก `tier` ใน Database แทน

#### ตารางการตั้งค่าที่มักต้องแก้

| ตัวแปร | Default | แก้ตอนไหน | วิธีแก้ |
|--------|---------|-----------|---------|
| `THUMB_SIZE` | (300, 300) | อยากให้ Thumbnail ใหญ่/เล็กกว่านี้ | แก้ tuple ใน `config.py` |
| `ALLOWED_EXTENSIONS` | ดูในโค้ด | อยากเพิ่ม/ลดนามสกุลไฟล์ | แก้ list ใน `config.py` |

> ⚠️ **ต้องรีสตาร์ทเซิร์ฟเวอร์ทุกครั้งที่แก้ `config.py`**

---

## 3. ระดับสมาชิก (Tier System)

ระบบมี 4 ระดับสมาชิก แต่ละระดับมีความจุและสิทธิ์ต่างกัน:

| Tier | ความจุ | สิทธิ์ | หมายเหตุ |
|------|--------|--------|----------|
| **Admin** | ∞ Unlimited | เห็นทุกไฟล์, จัดการ User ได้ | เข้า `/admin/users` ได้ |
| **Partner** | ∞ Unlimited | เห็นทุกไฟล์ | ตั้งได้เฉพาะ Admin |
| **Family** | 5 GB | เห็นแค่ของตัวเอง | สำหรับครอบครัว |
| **General** | 2 GB | เห็นแค่ของตัวเอง | Default สำหรับ User ใหม่ |

- ไฟล์อัปโหลด **ไม่จำกัดขนาด** ขอแค่ไม่เกิน Quota ที่มี
- ไฟล์ของแต่ละ User เก็บใน **โฟลเดอร์ส่วนตัว** (`uploads/<user_id>/`)
- Admin/Partner เห็นไฟล์ทุกคน แต่ User ทั่วไปเห็นแค่ของตัวเอง

---

## 4. Admin Console

### เข้าใช้งาน

1. Login ด้วยบัญชี Admin
2. กด **⚙️ Admin** ในเมนูด้านบน → จะพาไปที่ **Admin Console** (`/admin`)
3. Sidebar ด้านซ้ายนำทางได้แก่: 🏠 Dashboard, 👥 Users, 📊 Storage Stats, 📜 Activity Logs, 🔧 Settings

### 4.1 Dashboard (`/admin`)

- การ์ดสรุปภาพรวม: Users / Files / Storage Used / Recycle Bin / Active Share Links
- Quick Actions: จัดการ User, แก้ Settings, ดู Analytics, เช็ค Error
- สรุปค่า settings ปัจจุบัน + ปุ่ม **🧹 Run Cleanup Now**

### 4.2 User Management (`/admin/users`)

แสดงตารางรายชื่อผู้ใช้ทั้งหมด:

| คอลัมน์ | รายละเอียด |
|---------|------------|
| ID | หมายเลขผู้ใช้ |
| Email | อีเมล (Username) |
| Tier | Badge สีแยกระดับ (Admin/Partner/Family/General) |
| Quota | ความจุที่ได้รับ |
| Used | พื้นที่ใช้ไปแล้ว |
| Files | จำนวนไฟล์ |
| Created | วันที่สมัคร |
| Actions | ปุ่ม Edit |

### หน้า Edit User (`/admin/user/<id>`)

- **แก้ไข Email**
- **เปลี่ยน Tier** (dropdown: Admin/Partner/Family/General)
- **Reset Password** (ไม่บังคับ — ต้องผ่าน password policy)
- **Reset Backup Password/Phone** (ไม่บังคับ)
- **🗑️ Delete User** (ลบทั้ง User + ไฟล์ทั้งหมด)

### 4.3 Storage Analytics (`/admin/stats`)

- การ์ดสรุป: Total Files / Storage Used / In Recycle Bin / Users
- ตาราง usage ต่อ user พร้อม bar chart — 🟡 เตือนเมื่อใช้ ≥70%, 🔴 ≥90% ของ quota (∞ สำหรับ unlimited)
- ตารางจำนวน/ขนาดไฟล์แยกตาม category (Images/Videos/Audio/Others)

### 4.4 Activity Logs (`/admin/logs`)

- อ่าน `activity.log` ผ่านเว็บได้เลย ไม่ต้องเปิดไฟล์ (อ่านแบบ tail — เร็วแม้ log ใหญ่)
- กรองตาม level: All / Info / Errors + เลือกจำนวนบรรทัด 100 / 500 / 2000

### 4.5 Runtime Settings (`/admin/settings`) ⭐ ไม่ต้องแก้ไฟล์อีกต่อไป

**แก้ค่าระบบผ่านหน้าเว็บ มีผลทันที ไม่ต้อง restart** — ค่าถูกเก็บใน DB (ตาราง `app_settings`) และ override ค่า default ใน `config.py`:

| Setting | Default | ความหมาย |
|---------|---------|----------|
| Recycle Bin retention | 30 วัน | ไฟล์ในถังขยะเกินกี่วันค่อยลบถาวรอัตโนมัติ |
| Temp chunk max age | 24 ชม. | เก็บกวาด chunk อัปโหลดค้าง |
| Cleanup interval | 60 นาที | รอบการรัน background cleanup |
| Minimum password length | 8 | ใช้กับรหัสผ่าน "ใหม่" เท่านั้น (user เดิมไม่ถูกบังคับ) |
| Max ZIP download size | 4096 MB | ขนาดรวมสูงสุดของ batch ZIP |
| Duplicate upload policy | reject | reject = บล็อกไฟล์เนื้อหาซ้ำ (SHA-256), allow = อนุญาติ |
| Session idle timeout | 120 นาที | logout อัตโนมัติเมื่อไม่ได้ใช้งาน |

> 💡 ทุกการบันทึก Settings จะถูกบันทึกใน activity.log ด้วย (`SETTINGS UPDATED`)
> 💡 ถ้าต้องการกลับไปใช้ default ของ config.py — ลบแถวที่ตรงกันในตาราง `app_settings` ออก

---

## 5. การจัดการผู้ใช้ (User Management)

### 5.1 ดูรายชื่อผู้ใช้ทั้งหมด (ผ่านหน้าเว็บ)

เข้า `/admin/users` ด้วยบัญชี Admin

### 5.2 ดูรายชื่อผู้ใช้ทั้งหมด (ผ่านคำสั่ง)

```bash
cd /d/Coding_Project/my_cloud
.venv\Scripts\python.exe -c "
from app import app, db, User
with app.app_context():
    users = User.query.all()
    for u in users:
        print(f'ID: {u.id}, Email: {u.email}, Tier: {u.tier}, Quota: {u.get_quota_mb()}MB, Used: {u.usage_mb()}MB, Setup: {not u.phone_setup_required}')
"
```

### 5.3 รีเซ็ตรหัสผ่านให้ผู้ใช้

ถ้าผู้ใช้ลืมรหัสผ่านและไม่สามารถใช้ "Forgot Password" ได้ (เช่น ลืมเบอร์โทรด้วย)

**วิธีที่ 1: ผ่านหน้าเว็บ (ง่ายที่สุด)**
1. เข้า `/admin/users`
2. กด **Edit** ข้าง User ที่ต้องการ
3. ใส่รหัสผ่านใหม่ในช่อง **Reset Password**
4. กด **Save Changes**

**วิธีที่ 2: ผ่านคำสั่ง Python**
```bash
cd /d/Coding_Project/my_cloud
.venv\Scripts\python.exe -c "
from app import app, db, User
from werkzeug.security import generate_password_hash

with app.app_context():
    user = User.query.filter_by(email='user@example.com').first()
    if user:
        new_password = 'newpassword123'
        user.password_hash = generate_password_hash(new_password)
        db.session.commit()
        print(f'Reset password for {user.email} to: {new_password}')
    else:
        print('User not found')
"
```

> บอกผู้ใช้ให้ Login แล้วเปลี่ยนรหัสเองทันที

### 5.4 ลบผู้ใช้

**วิธีที่ 1: ผ่านหน้าเว็บ**
1. เข้า `/admin/users`
2. กด **Edit** ข้าง User ที่ต้องการลบ
3. กด **🗑️ Delete User**
4. ยืนยัน → ระบบลบทั้ง User และไฟล์ทั้งหมด

**วิธีที่ 2: ผ่านคำสั่ง Python**
```bash
cd /d/Coding_Project/my_cloud
.venv\Scripts\python.exe -c "
from app import app, db, User
import os

with app.app_context():
    user = User.query.filter_by(email='user@example.com').first()
    if user:
        # ลบไฟล์ของ User
        for f in user.files:
            if os.path.exists(f.path):
                os.remove(f.path)
        db.session.delete(user)
        db.session.commit()
        print(f'Deleted user: {user.email}')
    else:
        print('User not found')
"
```

### 5.5 เปลี่ยน Tier / Quota ของผู้ใช้

**Quota ควบคุมโดย Tier** ไม่ใช่ตัวเลขตรง ๆ:

| Tier | Quota |
|------|-------|
| Admin | Unlimited |
| Partner | Unlimited |
| Family | 5 GB |
| General | 2 GB |

**วิธีที่ 1: ผ่านหน้าเว็บ (แนะนำ)**
1. เข้า `/admin/users`
2. กด **Edit** ข้าง User ที่ต้องการ
3. เปลี่ยน **Tier** dropdown
4. กด **Save Changes**

**วิธีที่ 2: ผ่านคำสั่ง Python**
```bash
cd /d/Coding_Project/my_cloud
.venv\Scripts\python.exe -c "
from app import app, db, User
with app.app_context():
    user = User.query.filter_by(email='user@example.com').first()
    if user:
        user.tier = 'family'  # admin, partner, family, general
        db.session.commit()
        print(f'Updated tier for {user.email} to {user.tier}')
        print(f'New quota: {user.get_quota_mb()} MB')
    else:
        print('User not found')
"
```

### 5.6 ตั้ง/ถอดสิทธิ์ Admin

```bash
cd /d/Coding_Project/my_cloud
.venv\Scripts\python.exe -c "
from app import app, db, User
with app.app_context():
    user = User.query.filter_by(email='user@example.com').first()
    if user:
        user.tier = 'admin'  # หรือ 'general' ถ้าต้องการถอด
        db.session.commit()
        print(f'Tier updated: {user.tier}')
    else:
        print('User not found')
"
```

---

## 6. การจัดการพื้นที่จัดเก็บ (Quota)

### 6.1 ดูพื้นที่ใช้งานของแต่ละ User

```bash
cd /d/Coding_Project/my_cloud
.venv\Scripts\python.exe -c "
from app import app, db, User
with app.app_context():
    users = User.query.all()
    print('--- Storage Usage ---')
    for u in users:
        used = u.usage_mb()
        quota = u.get_quota_mb()
        if quota == 0:
            print(f'{u.email}: {used:.1f} MB / UNLIMITED ({u.tier})')
        else:
            pct = (used / quota * 100)
            print(f'{u.email}: {used:.1f} / {quota} MB ({pct:.1f}%) [{u.tier}]')
"
```

### 6.2 ดูขนาดโฟลเดอร์ uploads จริง (แยกตาม User)

```bash
# Windows PowerShell - ดูทั้งหมด
Get-ChildItem -Recurse -File uploads/ | Measure-Object -Property Length -Sum

# ดูรายละเอียดตาม User
Get-ChildItem -Directory uploads/ | ForEach-Object {
    $size = (Get-ChildItem -Recurse -File $_.FullName | Measure-Object -Property Length -Sum).Sum
    Write-Output "$($_.Name): $([math]::Round($size / 1MB, 2)) MB"
}

# หรือใช้ du (ถ้ามี Git Bash)
du -sh uploads/*
```

### 6.3 ล้าง Recycle Bin ทั้งหมด (ประหยัดพื้นที่)

```bash
cd /d/Coding_Project/my_cloud
.venv\Scripts\python.exe -c "
from app import app, db, FileRecord
import os
with app.app_context():
    deleted = FileRecord.query.filter_by(is_deleted=True).all()
    for f in deleted:
        if os.path.exists(f.path):
            os.remove(f.path)
        db.session.delete(f)
    db.session.commit()
    print(f'Permanently deleted {len(deleted)} files')
"
```

### 6.4 ล้าง Thumbnails เก่า (ถ้าพื้นที่เต็ม)

```bash
# ลบ Thumbnails ทั้งหมด ระบบจะสร้างใหม่อัตโนมัติ
rm -rf thumbnails/*
```

---

## 7. การดู Log และ Monitoring

### 7.1 ดู Activity Log

ไฟล์: `activity.log` (อยู่ในโฟลเดอร์หลัก)

```bash
# ดู 50 บรรทัดล่าสุด
tail -n 50 activity.log

# ดูทั้งหมด
cat activity.log

# ค้นหาคำว่า "ERROR"
grep ERROR activity.log

# ค้นหากิจกรรมของผู้ใช้เฉพาะคน
grep "user@example.com" activity.log
```

รูปแบบ Log:
```
2026-06-25 03:00:54 - INFO - [user@example.com] Logged in successfully from 127.0.0.1
2026-06-25 03:01:00 - INFO - [user@example.com] UPLOAD SUCCESS -> photo.jpg (images, 2.5 MB)
2026-06-25 03:05:00 - ERROR - [user@example.com] Failed login attempt for email: wrong@email.com
```

### 7.2 ดู Log ในเทอร์มินัล (Real-time)

เมื่อรัน `run.py` หรือ `tray_app.py` จะมี log พิมพ์ออกหน้าจอด้วย
```
[2026-06-25 03:00:54] ACTION: [user@example.com] Logged in successfully from 127.0.0.1
[2026-06-25 03:00:54] ERROR: [Unknown] Failed login attempt ...
```

### 7.3 ดูสถานะเซิร์ฟเวอร์

เข้าไปที่ `http://<IP>:5000/api/stats` (ต้อง Login ก่อน) จะได้ JSON:
```json
{
    "total_files": 15,
    "usage_mb": 256.5,
    "quota_mb": 2048,
    "percent": 12.5,
    "tier": "general"
}
```

---

## 8. การสำรองข้อมูล (Backup)

### สิ่งที่ต้องสำรอง

1. **ไฟล์ผู้ใช้** (`uploads/`) — สำคัญที่สุด (แยกตาม User ID)
2. **ฐานข้อมูล** (`instance/cloud.db`) — ข้อมูล User, ชื่อไฟล์, metadata, tier
3. **Log** (`activity.log`) — ถ้าต้องการเก็บประวัติ

### วิธีสำรอง

```bash
# สร้างโฟลเดอร์ backup พร้อมวันที่
$date = Get-Date -Format "yyyy-MM-dd"
mkdir "backup-$date"

# คัดลอก
Copy-Item -Recurse uploads/ "backup-$date/"
Copy-Item instance/cloud.db "backup-$date/"
Copy-Item activity.log "backup-$date/"

# บีบอัด
Compress-Archive -Path "backup-$date" -DestinationPath "backup-$date.zip"
```

### ตั้ง Schedule Backup (Windows Task Scheduler)

1. เปิด **Task Scheduler**
2. สร้าง **Basic Task** → ตั้งชื่อ "Windy Private Cloud Backup"
3. Trigger: **Daily** (หรือตามที่ต้องการ)
4. Action: **Start a Program**
5. Program: `powershell.exe`
6. Arguments: `-Command "Copy-Item -Recurse D:\Coding_Project\my_cloud\uploads\ D:\Backup\windy-private-cloud\uploads\; Copy-Item D:\Coding_Project\my_cloud\instance\cloud.db D:\Backup\windy-private-cloud\"`

---

## 9. การกู้คืนระบบ (Recovery)

### สถานการณ์ที่ 1: ลืมรหัสผ่าน Admin ทั้งหมด

**วิธีที่ 1:** รีเซ็ตผ่าน Python (ถ้าจำเบอร์โทร admin ได้)
```bash
cd /d/Coding_Project/my_cloud
.venv\Scripts\python.exe -c "
from app import app, db, User
from werkzeug.security import generate_password_hash
with app.app_context():
    admin = User.query.filter_by(email='admin@windyprivatecloud.local').first()
    if admin:
        admin.password_hash = generate_password_hash('newadminpass')
        db.session.commit()
        print('Admin password reset')
"
```

**วิธีที่ 2:** ลบแล้วสร้างใหม่ (ถ้าลืมทั้งหมดจริง ๆ)
```bash
cd /d/Coding_Project/my_cloud
# หยุดเซิร์ฟเวอร์ก่อน
rm instance/cloud.db
# รันใหม่ → ระบบจะสร้าง admin ใหม่ (admin@windyprivatecloud.local / admin)
.venv\Scripts\python.exe run.py
```

> ⚠️ **ผลกระทบ:** ลบ `cloud.db` จะทำให้:
> - ข้อมูล User ทั้งหมดหาย (ต้องสมัครใหม่)
> - รายการไฟล์ใน File Manager หาย (แต่ไฟล์จริงใน `uploads/` ยังอยู่)
> - ต้องอัปโหลดไฟล์ใหม่เข้าระบบ หรือเพิ่มเข้า DB ด้วยมือ

### สถานการณ์ที่ 2: ไฟล์ใน File Manager หาย แต่ไฟล์ใน uploads ยังอยู่

เกิดจาก `cloud.db` เสียหายหรือถูกลบ แต่ `uploads/` ยังอยู่ (แยกตาม User)

```bash
cd /d/Coding_Project/my_cloud
.venv\Scripts\python.exe -c "
from app import app, db, FileRecord, User
import os
from datetime import datetime

with app.app_context():
    admin = User.query.filter_by(tier='admin').first()
    if not admin:
        print('No admin found. Create admin first.')
        exit()
    
    # สแกน uploads/<user_id>/<category>/filename
    for user_dir in os.listdir('uploads'):
        if not user_dir.isdigit():
            continue
        user_id = int(user_dir)
        user = User.query.get(user_id)
        if not user:
            continue
            
        for cat in ['images', 'videos', 'others']:
            cat_path = os.path.join('uploads', user_dir, cat)
            if not os.path.exists(cat_path):
                continue
            for filename in os.listdir(cat_path):
                fpath = os.path.join(cat_path, filename)
                size = os.path.getsize(fpath)
                record = FileRecord(
                    filename=filename,
                    original_name=filename,
                    category=cat,
                    size=size,
                    user_id=user_id,
                    path=fpath,
                    created_at=datetime.fromtimestamp(os.path.getmtime(fpath))
                )
                db.session.add(record)
    db.session.commit()
    print('Rebuilt database from uploads folder')
"
```

### สถานการณ์ที่ 3: เซิร์ฟเวอร์ไม่ติด

1. ตรวจสอบว่าพอร์ต 5000 ไม่ถูกใช้โดยโปรแกรมอื่น
   ```bash
   netstat -ano | findstr :5000
   ```
2. ตรวจสอบ Python รันอยู่ไหม
   ```bash
   tasklist | findstr python
   ```
3. ลองรันด้วยโหมด Debug ดู Error
   ```bash
   .venv\Scripts\python.exe run.py
   ```

---

## 10. การรันเซิร์ฟเวอร์ในโหมด Production

> **สำคัญ:** ทุกคำสั่งใช้ Virtual Environment (`.venv`) เสมอ — ถ้ายังไม่มี สร้างก่อน:
> ```bash
> py -3 -m venv .venv
> .venv\Scripts\python.exe -m pip install -r requirements.txt
> ```

### แบบที่ 1: Script เดียวจบ (แนะนำ — Windows)

ดับเบิลคลิก `start_server.bat`:
- ตรวจสอบและสร้าง `.venv` อัตโนมัติถ้ายังไม่มี
- ติดตั้ง dependencies อัตโนมัติ
- เปิด browser ไป `http://localhost:5000` หลัง server พร้อม
- ปิดหน้าต่าง = หยุด server

### แบบที่ 2: Gunicorn (แนะนำ)

```bash
# ติดตั้ง gunicorn (มีใน requirements.txt แล้ว)
.venv\Scripts\python.exe -m pip install gunicorn

# รัน 2 workers
.venv\Scripts\gunicorn -w 2 -b 0.0.0.0:5000 run:app
```

> ⚠️ **gunicorn + HTTPS:** ถ้าใช้ gunicorn ไม่รองรับ SSL โดยตรง ต้องใช้ **nginx reverse proxy** แทน (ดูหัวข้อ [13.4](#134-ใช้-reverse-proxy-nginx-สำหรับ-https-จริง))

### แบบที่ 3: Flask โดยตรง (พัฒนา/ทดสอบ)

```bash
.venv\Scripts\activate
python run.py
```

### แบบที่ 4: System Tray (Windows — ใช้งานง่าย)

```bash
.venv\Scripts\python.exe tray_app.py
```

จะมีไอคอนอยู่บน System Tray:
- คลิกดู IP ของเซิร์ฟเวอร์
- คลิกเปิด QR Code
- คลิกเปิด Browser

### ตั้งให้รันอัตโนมัติตอนเปิดเครื่อง (Windows)

1. สร้าง shortcut ของ `start_server.bat` แล้ววางในโฟลเดอร์ startup:
   - กด **Win + R** → พิมพ์ `shell:startup` → Enter
   - วาง shortcut ลงในโฟลเดอร์ที่เปิด
2. ครั้งต่อไปเปิดเครื่อง Windy Private Cloud จะรันเองอัตโนมัติ

หรือสร้าง `.bat` เองแบบไม่แสดงหน้าต่าง console:
```batch
@echo off
cd /d D:\Coding_Project\my_cloud
start "" ".venv\Scripts\pythonw.exe" tray_app.py
```

---

## 11. การแก้ไขปัญหาเฉพาะหน้า

### ปัญหา: มือถือเข้าไม่ได้

| สาเหตุ | วิธีตรวจสอบ | วิธีแก้ |
|---------|-------------|---------|
| ไม่ได้เชื่อมต่อ WiFi เดียวกัน | ตรวจสอบ SSID มือถือ vs คอม | ให้เชื่อมต่อ WiFi เดียวกัน |
| Firewall บล็อค | `netsh advfirewall show allprofiles` | เปิดพอร์ต 5000 |
| IP เปลี่ยน | ตรวจสอบ IP ใน System Tray | ใช้ QR Code ใหม่ |
| เซิร์ฟเวอร์ไม่รัน | `tasklist \| findstr python` | รัน `.venv\Scripts\python.exe run.py` |

### เปิดพอร์ต 5000 ใน Windows Firewall

```powershell
# PowerShell (Run as Administrator)
New-NetFirewallRule -DisplayName "Windy Private Cloud" -Direction Inbound -Protocol TCP -LocalPort 5000 -Action Allow
```

### ปัญหา: อัปโหลดไฟล์ไม่สำเร็จ

1. ตรวจสอบ Quota ผู้ใช้เต็มไหม (`/api/stats` หรือ `/admin/users`)
2. ตรวจสอบพื้นที่ดิสก์คอมเหลือไหม
3. ดู Log ใน `activity.log` ว่ามี Error อะไร

### ปัญหา: ความเร็วอัปโหลดช้า

1. ตรวจสอบความเร็ว WiFi (5GHz เร็วกว่า 2.4GHz)
2. ใช้ Gunicorn แทน Flask Dev Server
3. ปิดโปรแกรมอื่นที่ใช้เน็ตเยอะ ๆ
4. ถ้าไฟล์ใหญ่มาก ใช้ Chunk Upload จะช่วยได้

---

## 12. การอัปเดตระบบ

### อัปเดต Dependencies

```bash
cd /d/Coding_Project/my_cloud
.venv\Scripts\python.exe -m pip install -r requirements.txt --upgrade
```

### อัปเดตโค้ด (ถ้ามีเวอร์ชันใหม่)

1. หยุดเซิร์ฟเวอร์
2. สำรอง `instance/cloud.db` และ `uploads/` ก่อน
3. แทนที่ไฟล์ใหม่
4. รันเซิร์ฟเวอร์ใหม่

### ตรวจสอบเวอร์ชัน Python ที่รองรับ

```bash
.venv\Scripts\python.exe --version
# ต้องเป็น 3.10+ (แนะนำ 3.12+)
```

---

## 13. การตั้งค่า HTTPS (SSL)

### HTTPS ใน LAN มีประโยชน์อย่างไร?

ถึงแม้เป็นระบบปิดใน LAN แต่ข้อมูลที่ส่งระหว่าง Browser ↔ Server ยังเป็น **plain text** ถ้ามีคนอื่นอยู่ในเครือข่ายเดียวกัน (WiFi หอพัก, WiFi ออฟฟิศ, LAN共享) เขาสามารถ:

- **ดักดูรหัสผ่าน** ตอน Login
- **ดักดูไฟล์** ที่อัปโหลด/ดาวน์โหลด
- **ขโมย Session Cookie** เพื่อปลอมตัวเป็นผู้ใช้

HTTPS จะเข้ารหัสข้อมูลทั้งหมด ป้องกันปัญหาเหล่านี้

### 13.1 วิธีเปิด HTTPS

#### ขั้นที่ 1: สร้าง Self-signed Certificate

```bash
cd /d/Coding_Project/my_cloud
python generate_cert.py
```

สคริปต์จะพยายามสร้าง cert ผ่าน 2 วิธี:
1. **cryptography library** (ถ้ามี) — สร้าง cert ตรง ๆ
2. **openssl CLI** (ถ้ามี) — สร้างผ่านคำสั่ง openssl
3. **Adhoc** — ถ้าไม่มีทั้งสอง ระบบจะใช้ cert ชั่วคราว (adhoc) ของ Flask ตอนรัน

ถ้าต้องการสร้างด้วย openssl ด้วยตนเอง:

```bash
openssl req -x509 -newkey rsa:2048 -keyout ssl/key.pem -out ssl/cert.pem -days 3650 -nodes -subj "/C=TH/O=WindyPrivateCloud/CN=localhost"
```

#### ขั้นที่ 2: เปิด USE_HTTPS ใน `.env`

```env
USE_HTTPS=1
```

#### ขั้นที่ 3: รันเซิร์ฟเวอร์

```bash
python run.py
```

เมื่อเปิด HTTPS ระบบจะ:
- เปลี่ยนทุก URL และ QR Code เป็น `https://` โดยอัตโนมัติ
- เพิ่ม **Strict-Transport-Security (HSTS)** header ให้เบราว์เซอร์จำไว้ว่าต้องใช้ HTTPS เท่านั้น

### 13.2 ข้อควรระวัง

| หัวข้อ | รายละเอียด |
|--------|------------|
| **Browser Warning** | Self-signed cert จะขึ้น "Your connection is not private" ให้คลิก **Advanced → Proceed to localhost (unsafe)** ทุกครั้งแรกที่เข้า |
| **Adhoc Cert** | ถ้าไม่มี cert จริง ระบบใช้ adhoc ของ Flask — cert จะเปลี่ยนทุกครั้งที่รีสตาร์ท ทำให้ browser เตือนทุกครั้ง |
| **HTTP ไม่ปิดอัตโนมัติ** | ระบบยังคงรับ HTTP ที่พอร์ต 5000 ด้วย (Flask ไม่รองรับ HTTPS-only โดยตรง) ต้องปิด HTTP ที่ Firewall ถ้าต้องการ |
| **พอร์ต 5000** | HTTPS ก็ใช้พอร์ต 5000 เหมือน HTTP |
| **gunicorn + HTTPS** | ถ้าใช้ gunicorn ต้องใช้ reverse proxy (nginx) เพื่อจัดการ SSL แทน |

### 13.3 เปิด Firewall สำหรับ HTTPS

```powershell
# PowerShell (Run as Administrator)
New-NetFirewallRule -DisplayName "Windy Private Cloud HTTPS" -Direction Inbound -Protocol TCP -LocalPort 5000 -Action Allow
```

> ถ้าเปิด Firewall ไว้แล้วสำหรับ HTTP (พอร์ต 5000) ไม่ต้องเปิดเพิ่ม — พอร์ตเดียวกัน

### 13.4 ใช้ Reverse Proxy (nginx) สำหรับ HTTPS จริง

ถ้าต้องการ cert จริง (ไม่ใช่ self-signed) และใช้ nginx เป็น reverse proxy:

```nginx
server {
    listen 443 ssl;
    server_name windyprivatecloud.local;
    
    ssl_certificate     /path/to/cert.pem;
    ssl_certificate_key /path/to/key.pem;
    
    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}

server {
    listen 80;
    server_name windyprivatecloud.local;
    return 301 https://$server_name$request_uri;
}
```

### 13.5 ตรวจสอบว่า HTTPS ทำงาน

1. เปิด browser ไปที่ `https://<IP>:5000`
2. คลิกไอคอนกุญแจ 🔒 ในแถบ URL
3. ตรวจสอบว่าใบรับรอง (Certificate) ถูกต้องและยังไม่หมดอายุ

```bash
# ดูวันหมดอายุ cert (ต้องมี openssl) หรือใช้ Python แทน
openssl x509 -in ssl/cert.pem -noout -enddate
```

```bash
# ทางเลือกไม่ต้องใช้ openssl: ตรวจผ่าน Python
.venv\Scripts\python.exe -c "from cryptography import x509; c=x509.load_pem_x509_certificate(open('ssl/cert.pem','rb').read()); print('Valid until:', c.not_valid_after_utc)"
```

### 13.6 ไม่ให้ขึ้นเตือน Certificate (Local Trusted CA)

ระบบใช้โมเดล **Private CA**: สร้าง Root CA (`ssl/rootCA.*`) ครั้งเดียว → ออก server cert ต่อจาก CA นี้ พร้อม SAN ครอบคลุม `localhost`, `127.0.0.1` และ **LAN IP ปัจจุบัน** (auto-detect)

**การกระจายความเชื่อถือ:**

| อุปกรณ์ | วิธี |
|---------|------|
| Windows (server) | รัน `start_server.bat trust` → restart browser |
| iOS | เปิด `http://<IP>:5000/static/windy-private-cloud-root.crt` → Install Profile → เปิดสวิตช์ใน Certificate Trust Settings |
| Android | เปิด URL เดียวกัน → Settings → Security → Install a certificate → CA certificate |

**ข้อควรรู้:**
- ไฟล์ `rootCA.key` เก็บในเครื่อง server เท่านั้น **ห้ามแจกจ่าย** (แจกเฉพาะ `windy-private-cloud-root.crt`)
- ถ้า LAN IP เปลี่ยน: รัน `start_server.bat` ใหม่ → ระบบตรวจ SAN แล้ว re-issue server cert เอง (CA เดิม อุปกรณ์ไม่ต้องติดตั้งซ้ำ)
- ตรวจสอบว่า CA ติดตั้งแล้ว: `certutil -user -store Root | findstr "Windy"`

---

> ถ้ามีปัญหาที่ไม่สามารถแก้ได้ด้วยคู่มือนี้ ตรวจสอบ Log ใน `activity.log` และส่ง Error ที่พบให้ทีมพัฒนาทราบ
