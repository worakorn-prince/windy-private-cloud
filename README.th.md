> 📖 English version: [README.md](README.md)

# Windy Private Cloud — Private Cloud for LAN

![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg) ![Python](https://img.shields.io/badge/Python-3.12-blue.svg) ![CI](https://github.com/worakorn-prince/windy-private-cloud/actions/workflows/ci.yml/badge.svg) ![Release](https://img.shields.io/github/v/release/worakorn-prince/windy-private-cloud)

> **Private Cloud สำหรับวง LAN** — โอนไฟล์ระหว่างมือถือ ↔ คอมโดยตรง ไม่ผ่านตัวกลางภายนอก ไม่ต้องใช้เน็ตมือถือ ความเร็วสูงสุดตาม WiFi ที่มี

## 📸 ตัวอย่างหน้าจอ

![Windy Private Cloud](assets/windy-private-cloud.png)

---

## ✨ ฟีเจอร์ทั้งหมด

| ฟีเจอร์ | รายละเอียด |
|---------|------------|
| **🏷️ Tier System** | 4 ระดับสมาชิก (Admin, Partner, Family, General) แต่ละระดับมีความจุและสิทธิ์ต่างกัน |
| **📁 Private Folders** | ไฟล์ของใครของมัน แยกโฟลเดอร์ตาม User ไม่เห็นของคนอื่น (ยกเว้น Admin/Partner) |
| **📱 QR Code Connect** | สแกนปุ๊บ เข้าหน้าเว็บปั๊บ ไม่ต้องพิมพ์ IP |
| **📤 Drag & Drop** | ลากไฟล์ลงหน้าเว็บได้เลย |
| **📊 Progress Bar** | แสดงเปอร์เซ็นต์อัปโหลดแบบเรียลไทม์ |
| **🧩 Chunk Upload** | แบ่งไฟล์ใหญ่เป็นชิ้น ๆ อัปโหลดต่อจากครั้งที่หลุดได้ |
| **🖼️ Thumbnail** | รูปภาพแสดงตัวอย่างอัตโนมัติ ไม่ต้องโหลดต้นฉบับทุกครั้ง |
| **🗂️ หมวดหมู่ไฟล์** | Images / Videos / Others แยกอัตโนมัติ |
| **♻️ Recycle Bin** | ลบไฟล์เข้าถังขยะ กู้คืนได้ (หมดอายุอัตโนมัติใน 30 วัน) |
| **☑️ Batch Operations** | เลือกหลายไฟล์ ลบ/กู้คืน/ดาวน์โหลด ZIP ทีเดียว |
| **🎬 Video Streaming** | เล่นวิดีโอในเว็บได้ รองรับ seek (Range Request) + Thumbnail อัตโนมัติ |
| **📄 Pagination** | โหลดไฟล์เป็นชุด ๆ (Load More) รองรับไฟล์หลายพันไม่กระตุก |
| **🧹 Auto Cleanup** | เก็บกวาดถังขยะหมดอายุ, temp chunks ค้าง, ZIP เก่า อัตโนมัติทุกชั่วโมง |
| **🎵 Audio Category** | เพลง/ไฟล์เสียงแยกหมวด เล่นในเว็บได้เลย |
| **🍎 HEIC Support** | รูป iPhone (.heic) มี thumbnail อัตโนมัติ |
| **👯 Duplicate Detection** | ตรวจไฟล์ซ้ำด้วย SHA-256 ตอนอัปโหลด ไม่เปลืองพื้นที่ |
| **🔗 Share Link** | สร้างลิงก์แชร์ไฟล์สาธารณะ ตั้งวันหมดอายุ + revoke ได้ |
| **📜 Admin Log Viewer** | ดู Activity Log ในเว็บ กรองตาม level ได้ |
| **📊 Storage Analytics** | กราฟการใช้พื้นที่ต่อ User/หมวด + ปุ่ม Cleanup |
| **⏰ Session Security** | Auto logout เมื่อ idle + Remember Me 30 วัน |
| **🔍 Search** | ค้นหาไฟล์ตามชื่อ |
| **📝 Text Share** | แชร์ข้อความ/ลิงก์ ระหว่างมือถือ-คอม |
| **📋 Cloud Clipboard** | Copy จากมือถือ → Paste ในคอม |
| **📱 PWA** | เพิ่ม "Add to Home Screen" บนมือถือ |
| **🌓 Dark Mode** | สลับโหมดมืด/สว่าง |
| **📶 System Tray** | แสดง IP + QR Code บน Taskbar |
| **⚙️ Admin Dashboard** | จัดการ User เปลี่ยน Tier/Quota/Password ได้ |
| **🖥️ Admin Console** | ศูนย์กลางการดูแลระบบ (`/admin`) — Dashboard, Users, Stats, Logs, Settings ในหน้าเดียว |
| **🔧 Runtime Settings** | แก้ค่าระบบผ่านเว็บได้เลย (retention, cleanup, password policy, ZIP cap ฯลฯ) ไม่ต้องแก้ `.env` ไม่ต้อง restart |
| **🔒 Security** | Hash รหัสผ่าน, Rate Limit, CSRF, Path Traversal Protection |
| **🔐 HTTPS** | รองรับ SSL/TLS self-signed cert ป้องกันการดักจับข้อมูลใน LAN |

---

## 🏷️ ระดับสมาชิก (Tier System)

| Tier | ความจุ | สิทธิ์ | หมายเหตุ |
|------|--------|--------|----------|
| **Admin** | ∞ Unlimited | เห็นทุกไฟล์ จัดการ User ได้ | ตั้งได้เฉพาะ Admin |
| **Partner** | ∞ Unlimited | เห็นทุกไฟล์ | ตั้งได้เฉพาะ Admin |
| **Family** | 5 GB | เห็นแค่ของตัวเอง | Default สำหรับครอบครัว |
| **General** | 2 GB | เห็นแค่ของตัวเอง | **Default สำหรับ User ใหม่** |

> ไฟล์อัปโหลด **ไม่จำกัดขนาด** ขอแค่ไม่เกิน Quota ที่มี

---

## 🚀 วิธีใช้งาน

### 1. สร้าง Virtual Environment และติดตั้ง Dependencies

```bash
py -3 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

> **หมายเหตุ:** หรือดับเบิลคลิก `start_server.bat` ได้เลย — script จะสร้าง venv + ติดตั้ง dependencies ให้อัตโนมัติถ้ายังไม่มี

### 2. ตั้งค่า Environment Variable (สำคัญ!)

คัดลอก `.env.example` เป็น `.env` และแก้ไข:

```bash
copy .env.example .env
```

แก้ไข `.env`:
```
WINDY_SECRET_KEY=your-random-secret-key-here-change-me-now
USE_HTTPS=0                         # 1 = เปิด HTTPS, 0 = ปิด
```

### การตั้งค่าเสริม (Optional) — เพิ่มใน `.env` ได้

| ตัวแปร | Default | ความหมาย |
|--------|---------|----------|
| `RECYCLE_RETENTION_DAYS` | 30 | จำนวนวันก่อนไฟล์ในถังขยะถูกลบถาวรอัตโนมัติ |
| `TEMP_CHUNK_MAX_AGE_HOURS` | 24 | ชั่วโมงก่อนเก็บกวาด chunk อัปโหลดค้าง |
| `CLEANUP_INTERVAL_MINUTES` | 60 | รอบการรัน Auto Cleanup |
| `PASSWORD_MIN_LENGTH` | 8 | ความยาวรหัสผ่านขั้นต่ำ |
| `ZIP_MAX_TOTAL_BYTES` | 4 GB | ขนาดรวมสูงสุดของ ZIP Download |

> Admin สั่งเก็บกวาดทันทีได้จากหน้า Admin (ปุ่ม Cleanup) หรือ `POST /admin/cleanup/run`

### 3. รันเซิร์ฟเวอร์

#### แบบที่ 1: Script เดียวจบ (แนะนำ — Windows)
ดับเบิลคลิก `start_server.bat` — **จัดการครบในไฟล์เดียว**: สร้าง venv → ติดตั้ง dependencies → เช็ค/สร้าง SSL cert อัตโนมัติ (ถ้าเปิด `USE_HTTPS=1`) → รัน server → เปิด browser

- โหมด System Tray: รัน `start_server.bat tray`

#### แบบที่ 2: Flask (พัฒนา/ทดสอบ)
```bash
.venv\Scripts\activate
python run.py
```

#### แบบที่ 3: Production server (ใช้งานจริง)
```bash
.venv\Scripts\python.exe run.py
```
> `run.py` ใช้ **Cheroot** (production WSGI server, รองรับ SSL บน Windows) อัตโนมัติ — ไม่ต้องตั้งค่าอะไรเพิ่ม
> หมายเหตุ: gunicorn **ใช้ไม่ได้บน Windows** อย่าใช้คำสั่ง gunicorn บนเครื่อง Windows

### 🧰 เครื่องมือเสริม

| คำสั่ง | หน้าที่ |
|--------|---------|
| `.venv\Scripts\python.exe backup.py` | Backup DB + log → `backups/` (เก็บ 14 ชุดล่าสุด) |
| `.venv\Scripts\python.exe backup.py --with-uploads` | Backup รวมไฟล์ผู้ใช้ทั้งหมด |
| `.venv\Scripts\python.exe tests\smoke_test.py` | รันชุดทดสอบระบบ (72 checks) |
| `GET /health` | Health check (JSON: db/disk/https status) |

#### แบบที่ 4: System Tray (Windows)
```bash
.venv\Scripts\python tray_app.py
```

### 4. เชื่อมต่อจากมือถือ

1. เปิดเบราว์เซอร์มือถือ
2. ไปที่ `http://<IP-คอม>:5000` (หรือ `https://` ถ้าเปิด HTTPS)
3. หรือสแกน QR Code ที่หน้า `/connect-qr`

### 4.5 Back-office (สำหรับ Admin — แยกจากเว็บหลัก)

- URL: `http(s)://<IP>:5001` — **login ด้วยบัญชี Admin เท่านั้น**
- จัดการได้ครบ: Dashboard, Users (สร้าง/แก้/ลบ), Storage Stats, Activity Logs, Settings
- Session แยกจากเว็บหลักสนิท | ต้องเปิด Firewall พอร์ต **5001** ด้วยถ้าจะเข้าจากเครื่องอื่น

### 5. Login ครั้งแรก (Admin)

- **Email:** `admin@windyprivatecloud.local`
- **Password:** `admin`
- ระบบจะบังคับให้ตั้ง **เบอร์โทร** ก่อนใช้งาน

---

## 🗂️ โครงสร้างโปรเจกต์

```
windy-private-cloud/
│
├── app.py                    # แอปหลัก (Flask)
├── config.py                 # การตั้งค่า
├── run.py                    # จุดเริ่มต้น (Entry point)
├── tray_app.py               # System Tray สำหรับ Windows
├── generate_cert.py          # สร้าง Self-signed SSL Certificate
├── start_server.bat          # Script รันระบบ (Windows) — สร้าง venv อัตโนมัติ
├── requirements.txt          # Dependencies
├── .venv/                    # Virtual Environment
├── .env                      # Environment variables
├── .env.example              # ตัวอย่าง .env
│
├── activity.log              # Log กิจกรรม
├── instance/cloud.db         # SQLite Database
│
├── uploads/                  # ไฟล์ที่ผู้ใช้อัปโหลด (แยกตาม User)
│   ├── 1/                    # User ID 1 (Admin)
│   │   ├── images/
│   │   ├── videos/
│   │   └── others/
│   ├── 2/                    # User ID 2
│   │   ├── images/
│   │   ├── videos/
│   │   └── others/
│   └── temp/                 # ไฟล์ชั่วคราวระหว่าง Chunk Upload
│
├── thumbnails/               # รูปย่อ (Thumbnail) แยกตาม User
│
├── static/                   # ไฟล์ static
│   ├── manifest.json         # PWA manifest
│   ├── icons/                # ไอคอน PWA
│   └── connect_qr.png        # QR Code ล่าสุด
│
└── templates/                # HTML Templates
    ├── base.html
    ├── login.html
    ├── register.html
    ├── index.html
    ├── gallery.html
    ├── all_files.html
    ├── search.html
    ├── qr.html
    ├── text_share.html
    ├── recycle_bin.html
    ├── setup_phone.html
    ├── change_password.html
    ├── forgot_password.html
    ├── admin_users.html        # จัดการ User (Admin)
    └── admin_edit_user.html    # แก้ไข User (Admin)
```

---

## 🔒 Security สำหรับ LAN

แม้ใช้ในวง LAN ก็ยังมีความเสี่ยงจากคนในวงเดียวกัน ระบบนี้จัดการให้แล้ว:

- ✅ **Secret Key** จาก Environment Variable (ไม่ใช่ Hardcoded)
- ✅ **Password Policy** อย่างน้อย 8 ตัวอักษร ผสมตัวอักษร + ตัวเลข
- ✅ **Password Hashing** ด้วย `werkzeug.security`
- ✅ **Rate Limiting** 5 ครั้ง/นาที ต่อ IP (ป้องกัน Brute Force)
- ✅ **CSRF Protection** ทุกฟอร์ม POST
- ✅ **Path Traversal Check** ก่อนลบ/ดาวน์โหลดไฟล์
- ✅ **Security Headers** (X-Content-Type-Options, X-Frame-Options, etc.)

## 🔐 เปิดใช้งาน HTTPS (SSL/TLS)

HTTPS ป้องกันการดักจับข้อมูลกลางทาง เช่น รหัสผ่าน ไฟล์ที่อัปโหลด/ดาวน์โหลด ภายในเครือข่ายเดียวกัน

### วิธีเปิด

1. **สร้าง Self-signed Certificate** (เลือกอย่างใดอย่างหนึ่ง):
   ```bash
   python generate_cert.py
   ```
   หรือรัน openssl โดยตรง:
   ```bash
   openssl req -x509 -newkey rsa:2048 -keyout ssl/key.pem -out ssl/cert.pem -days 3650 -nodes -subj "/C=TH/O=WindyPrivateCloud/CN=localhost"
   ```

2. **เปิด USE_HTTPS ใน `.env`**:
   ```
   USE_HTTPS=1
   ```

3. **รันเซิร์ฟเวอร์** (เหมือนเดิม):
   ```bash
   python run.py
   ```

### ข้อควรรู้

- **Self-signed cert** → เบราว์เซอร์จะเตือน "Not Secure" ให้คลิก **Advanced → Proceed** (ปลอดภัยสำหรับ LAN)
- **Adhoc cert** → ถ้าไม่มี cert ใน `ssl/` ระบบจะสร้าง cert ชั่วคราวให้อัตโนมัติ (แต่จะเปลี่ยนทุกครั้งที่รีสตาร์ท)
- **HTTP → HTTPS redirect** → ไม่มีอัตโนมัติ ต้องใช้ HTTPS อย่างเดียว
- **พอร์ต 5000** → ต้องเปิดทั้ง 5000/TCP (HTTP) และถ้าใช้ HTTPS ก็ใช้พอร์ตเดียวกัน

### ✨ ไม่ให้ขึ้นเตือน Certificate (Local Trusted CA)

ระบบสร้าง **Root CA ของเราเอง** แล้วออกใบรับรองให้ server โดยครอบคลุม `localhost` + `127.0.0.1` + **IP ในวง LAN อัตโนมัติ** — ติดตั้ง CA ครั้งเดียว เตือนหายถาวร:

**Windows (เครื่อง server):**
```bash
start_server.bat trust
```
เสร็จแล้ว restart browser → ไม่มี warning อีก

**มือถือ:** เปิด browser ไปที่ `http://<IP>:5000/static/windy-private-cloud-root.crt` แล้วติดตั้ง:
- **iOS:** ดาวน์โหลด → Settings → Profile Downloaded → Install → จากนั้น Settings → General → About → **Certificate Trust Settings** → เปิดสวิตช์ Windy Private Cloud Root CA
- **Android:** Settings → Security → **Install a certificate** → CA certificate → เลือกไฟล์ที่ดาวน์โหลด

> 💡 ถ้า IP ของคอมเปลี่ยน แค่รัน `start_server.bat` ใหม่ — ระบบตรวจเองแล้ว re-issue cert ให้อัตโนมัติ (CA ตัวเดิม ไม่ต้องติดตั้งซ้ำบนอุปกรณ์ใด ๆ)

---

## 📱 ใช้งานบนมือถือ

1. เปิด Safari (iOS) หรือ Chrome (Android)
2. เข้า URL ของคอม
3. กด **Share → Add to Home Screen**
4. ใช้งานเหมือน Native App!

---

## 🐛 Troubleshooting

| ปัญหา | แก้ไข |
|-------|--------|
| มือถือเข้าไม่ได้ | ตรวจสอบว่าคอมและมือถืออยู่บน WiFi เดียวกัน |
| Firewall บล็อค | เปิดพอร์ต 5000 ใน Windows Firewall (ทั้ง HTTP และ HTTPS) |
| เบราว์เซอร์เตือน "Not Secure" | ปกติสำหรับ self-signed cert — คลิก Advanced → Proceed |
| IP เปลี่ยน | ใช้ QR Code หน้า `/connect-qr` จะสร้าง QR ใหม่ตาม IP ปัจจุบัน |
| อัปโหลดไฟล์ไม่ได้ | ตรวจสอบ Quota อาจเต็ม (`/api/stats`) |
| ลืมรหัสผ่าน | ใช้ "Forgot Password" กรอก Email + เบอร์โทรที่ตั้งไว้ |

---

## 📚 คู่มือเพิ่มเติม

- **[USER_GUIDE.md](USER_GUIDE.md)** — คู่มือการใช้งานสำหรับผู้ใช้ทั่วไป
- **[ADMIN_GUIDE.md](ADMIN_GUIDE.md)** — คู่มือการดูแลระบบสำหรับ Admin

---

## 📜 License

Released under the [MIT License](LICENSE). Copyright (c) 2026 worakorn-prince.

## 🤝 Contributing

ดูรายละเอียดได้ที่ [CONTRIBUTING.md](CONTRIBUTING.md)

## 🔐 Security

พบช่องโหว่ โปรดรายงานตาม [SECURITY.md](SECURITY.md) (ห้ามเปิด public issue)

---

> **Windy Private Cloud** — สร้างด้วย ❤️ สำหรับการโอนไฟล์ในวง LAN ที่รวดเร็วและปลอดภัย
