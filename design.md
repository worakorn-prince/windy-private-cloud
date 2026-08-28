# Windy Private Cloud — Feature Expansion Design

> เอกสารออกแบบสำหรับการขยายฟีเจอร์ | จัดทำโดย Planning Agent | 2026-08-25
> ผู้ดำเนินการ: Building Agent | อ้างอิงโค้ดจริง: `app.py` (979 บรรทัด), `config.py`

---

## 1. ภาพรวมและเป้าหมาย

ยกระดับ Windy Private Cloud จาก "โอนไฟล์ได้" เป็น "ใช้งานเป็นคลาวด์จริง" ด้วย 3 เป้าหมาย:

1. **UX รองรับไฟล์จำนวนมาก** — เลือกหลายไฟล์, แบ่งหน้า, เล่นสื่อในเว็บได้
2. **บำรุงรักษาอัตโนมัติ** — ถังขยะหมดอายุ, เก็บกวาด temp chunks, ไม่มีขยะค้าง
3. **ความปลอดภัยและการแชร์** — password policy เข้มขึ้น, share link, session timeout

## 2. Scope แบ่งเป็น 3 เฟส

| เฟส | ฟีเจอร์ | ความสำคัญ |
|-----|---------|-----------|
| **Phase 0** | เตรียมโครงสร้าง (helpers, schema migration, config) | บังคับก่อนเริ่ม |
| **Phase 1** | Pagination, Batch + ZIP, Video Streaming, Auto Cleanup, Password Policy, Clipboard Fix | สูง |
| **Phase 2** | Audio Category, HEIC, Duplicate Detection, Share Link | กลาง |
| **Phase 3** | Admin Log Viewer, Analytics, Session Timeout / Remember Me | ต่ำ |

---

## 3. สถาปัตยกรรมปัจจุบัน (สรุปจากโค้ดจริง)

- **Stack:** Flask + SQLAlchemy (SQLite `instance/cloud.db`) + Flask-Limiter (memory://) + Flask-WTF CSRF + PIL + qrcode
- **Models:** `User` (email, tier, backup_password_hash), `FileRecord` (filename, original_name, category, size, user_id, path, is_deleted, deleted_at)
- **Storage:** `uploads/<user_id>/<category>/` + `thumbnails/<user_id>/<category>/` + `uploads/temp/<file_id>/chunk_N`
- **Visibility:** `can_see_all_files()` = tier admin/partner เห็นทุกไฟล์
- **ปัญหาที่พบและต้องแก้ระหว่างทาง:**
  - Listing routes (`/all-files`, `/gallery`, `/search`, `/recycle-bin`) ใช้ `.all()` โหลดทุก record
  - Logic visibility branch ซ้ำกัน 4 จุด → ควร extract เป็น helper เดียว
  - Logic purge ไฟล์ (ลบ physical + thumb + record) inline อยู่ใน `permanent_delete` และ `admin_edit_user` → ต้อง extract ก่อนทำ Auto Cleanup
  - `clipboards = {}` เป็น in-memory dict → หายตอน restart, พังกับ gunicorn `-w 2`
  - `db.create_all()` **ไม่เติม column ใหม่** ให้ตารางเดิม → ต้องมี migration helper
  - `hashlib` import แล้วแต่ยังไม่ได้ใช้ (รอทำ Duplicate Detection)

---

## 4. Phase 0 — งานเตรียม (บังคับ)

### 4.1 Config เพิ่มใน `config.py`

```python
RECYCLE_RETENTION_DAYS   = int(os.environ.get('RECYCLE_RETENTION_DAYS', 30))
TEMP_CHUNK_MAX_AGE_HOURS = int(os.environ.get('TEMP_CHUNK_MAX_AGE_HOURS', 24))
CLEANUP_INTERVAL_MINUTES = int(os.environ.get('CLEANUP_INTERVAL_MINUTES', 60))
ZIP_MAX_TOTAL_BYTES      = 4 * 1024 * 1024 * 1024   # 4 GB cap
PASSWORD_MIN_LENGTH      = 8
SESSION_IDLE_MINUTES     = int(os.environ.get('SESSION_IDLE_MINUTES', 120))
REMEMBER_ME_DAYS         = 30
DUPLICATE_POLICY         = os.environ.get('DUPLICATE_POLICY', 'reject')  # reject | allow
```

### 4.2 Extract helpers ใน `app.py`

| Helper ใหม่ | ดึงมาจาก | ใช้โดย |
|-------------|----------|--------|
| `base_visible_query(user, include_deleted=False)` | branch ซ้ำใน index/gallery/all-files/search/recycle-bin | ทุก listing route + API |
| `purge_record(record)` | body ของ `permanent_delete` (ลบไฟล์ + thumb + DB row, try/except + write_log) | permanent_delete, Auto Cleanup, batch, admin delete user |
| `validate_password(pw) -> str \| None` | เงื่อนไขใหม่ §5.5 | register, change-password, forgot-password, admin reset |

### 4.3 Schema Migration Helper (SQLite)

เพิ่มฟังก์ชัน `ensure_schema()` รันใน `app_context()` หลัง `db.create_all()`:

- เปิด connection ตรวจ `PRAGMA table_info(files)`
- ถ้าไม่มี column `file_hash` → `ALTER TABLE files ADD COLUMN file_hash VARCHAR(64)`
- `CREATE INDEX IF NOT EXISTS idx_files_user_hash ON files(user_id, file_hash)`
- `PRAGMA journal_mode=WAL` ลด lock ระหว่าง cleanup กับ upload

### 4.4 กฎร่วมสำหรับ Endpoint ใหม่ทุกตัว

- JSON POST ต้องส่ง header `X-CSRFToken` (template ใช้ `csrf_token()` ที่มีอยู่แล้ว)
- ทุก endpoint ตรวจ `session.get('logged_in')` + permission แบบเดิม (owner หรือ `can_see_all_files()` สำหรับอ่าน, owner หรือ `is_admin()` สำหรับลบ)
- Response ของ batch/API เป็น JSON `{ok, processed, failed:[{id, reason}]}`
- เขียน log ผ่าน `write_log()` ทุก action

---

## 5. Phase 1 — ฟีเจอร์หลัก

### 5.1 Pagination / Lazy Loading

**Routes แก้ไข:** `/all-files`, `/gallery`, `/search` — รับ `?page=1&per_page=50` (gallery default 60)

**API ใหม่:** `GET /api/files?q=&category=&page=&per_page=`

```json
{ "files": [{"id":1,"name":"a.jpg","category":"images","size":123,
             "url":"/download/1","thumb_url":"/thumbnail/1"}],
  "page": 1, "has_next": true }
```

**UI:** ปุ่ม "Load More" (AJAX เรียก `/api/files` ต่อท้าย grid) สำหรับ gallery/all-files, ส่วน search ใช้ pager ลิงก์ธรรมดา

**Acceptance:** ผู้ใช้ 5,000 ไฟล์ → หน้าแรกโหลด ≤ 50 records ทุก route, Load More ต่อได้ไม่จำกัด, filter ตาม category ได้

### 5.2 Batch Operations + ZIP Download

**Routes ใหม่:**

| Route | Method | ทำอะไร |
|-------|--------|--------|
| `/files/batch-delete` | POST JSON `{ids:[]}` | soft delete ทีละ id (reuse logic เดิม + `deleted_at=utcnow`) |
| `/files/batch-restore` | POST JSON | restore จากถังขยะ |
| `/files/batch-permanent-delete` | POST JSON | `purge_record()` ทีละ id |
| `/download-zip?ids=1,2,3` | GET | สร้าง ZIP แล้วส่งกลับ |

**ZIP algorithm:**
1. Filter ids ตาม permission, ข้าม id ที่ไฟล์หาย/is_deleted
2. รวมขนาด ถ้าเกิน `ZIP_MAX_TOTAL_BYTES` → 413 พร้อมข้อความ
3. เขียน ZIP ลง `uploads/temp/zips/<uuid>.zip` (ไม่สร้างใน RAM) ตั้งชื่อ arcname เป็น `original_name` (กันซ้ำด้วย prefix)
4. `send_file()` พร้อม `as_attachment`, ชื่อ `windy-private-cloud-YYYYmmdd-HHMMSS.zip`, compression = STORED (สื่อ compress ไม่คุ้ม เร็วกว่า)
5. ZIP ไฟล์อายุ > 1 ชม. ถูกเก็บกวาดโดย Cleanup Job (§5.4) — ไม่ต้องลบทันทีหลัง send

**UI:** checkbox มุมการ์ด/แถว + "เลือกทั้งหมด" + floating action bar (นับจำนวน, ปุ่ม ดาวน์โหลด ZIP / ลบ / ลบถาวร-เฉพาะถังขยะ) — แก้ที่ `all_files.html`, `gallery.html`, `recycle_bin.html`

**Acceptance:** เลือก 100 ไฟล์ลบได้ใน transaction เดียว, ZIP หลาย GB ไม่กิน RAM เกิน, ไฟล์ของคนอื่นที่ส่ง id มาโดน filter ทิ้ง (ข้ามพร้อม log)

### 5.3 Video Streaming + Preview

**Route ใหม่:** `GET /stream/<int:file_id>` — permission เหมือน `/download`, ใช้ `send_from_directory(..., conditional=True)` เพื่อรองรับ **Range Request** (seek ใน `<video>` ได้) พร้อม mimetype map ชัดเจน: `mp4→video/mp4, webm→video/webm, mov→video/quicktime, mkv→video/x-matroska`

**Video Thumbnail:** dependency ใหม่ `opencv-python-headless`
- `create_video_thumb(path)`: เปิด `cv2.VideoCapture` กระโดดไป ~1 วินาที (fallback frame แรก), resize ตาม `THUMB_SIZE`, บันทึก `.jpg` (ชื่อไฟล์ = stem + `.jpg`)
- ผูกเข้า `create_thumbnail()` เดิม: ถ้า category = videos → เรียก video thumb; ถ้า fail คืน False (UI แสดงไอคอน 🎬 แทน)
- Route `/thumbnail` ต้องคำนวณชื่อ thumb ตาม category (images = ชื่อเดิม, videos = stem + `.jpg`)
- อัปโหลดเก่าไม่มี thumb → lazy-generate ใน route `/thumbnail` ใช้ได้เลย

**UI:** คลิกการ์ดใน gallery/all-files → modal lightbox: รูป = `<img>`, วิดีโอ = `<video controls preload="metadata" src="/stream/N">`; ปุ่มลบ/ดาวน์โหลดใน modal

**Acceptance:** เล่น mp4 บนมือถือลาก seek ได้ทันที, ไฟล์ 2 GB เล่นได้โดยไม่โหลดทั้งไฟล์, mkv/mov มี mimetype ถูกต้อง

### 5.4 Auto Cleanup (Background Job)

**สถาปัตยกรรม:** daemon thread เริ่มตอน app start (`start_cleanup_scheduler()`), loop ทุก `CLEANUP_INTERVAL_MINUTES`

**Guard สำหรับ gunicorn -w 2:** marker file `instance/.last_cleanup` — ตรวจ mtime ก่อนรัน ถ้ายังไม่ถึง interval ให้ข้าม (best-effort, ทุก operation idempotent จึงปลอดภัยแม้ race)

**งาน 3 อย่าง:**
1. **Recycle Bin expiry:** query `is_deleted=True AND deleted_at < now - RETENTION_DAYS` → `purge_record()` ทีละแถว
2. **Temp chunks:** ลบ `uploads/temp/<file_id>/` ที่ mtime เก่ากว่า `TEMP_CHUNK_MAX_AGE_HOURS`
3. **ZIP leftovers:** ลบไฟล์ใน `uploads/temp/zips/` อายุ > 1 ชม.

**เพิ่ม:** `POST /admin/cleanup/run` (admin only) สำหรับรัน manual + flash สรุปผล

**Acceptance:** ไฟล์ในถังขยะเกิน 30 วันหายภายใน 1 ชม., chunk ค้างจากอัปโหลดที่ยกเลิกถูกเก็บ, รัน 2 workers ไม่ error

### 5.5 Password Policy

`validate_password(pw)`: ยาว ≥ `PASSWORD_MIN_LENGTH` (8) + มีทั้งตัวอักษรและตัวเลข → คืนข้อความ error ภาษาอังกฤษตามสไตล์เดิม

**จุดที่ apply:** `register`, `change-password`, `forgot-password` step 2, `admin_edit_user` (reset password) — **user เดิมไม่ถูกบังคับ** จนกว่าจะเปลี่ยนรหัสเอง

**Acceptance:** `abcd1234` ผ่าน, `12345678` / `abcdefgh` / `abc123` ไม่ผ่านพร้อมข้อความชัดเจน

### 5.6 Fix: Cloud Clipboard เป็น DB-backed (แก้บั๊กเดิม)

- Model ใหม่ `ClipboardEntry(user_email unique, content Text, updated_at)`
- `/clipboard` GET/POST เปลี่ยนจาก dict `clipboards` → upsert/query ตารางนี้
- ลบ dict เดิมทิ้ง — แก้ทั้งปัญหาหายตอน restart และ worker ไม่เห็นข้อมูลกัน

---

## 6. Phase 2 — ฟีเจอร์เสริม (ยังไม่อิมพลิเมนต์ในรอบนี้)

### 6.1 หมวด Audio — `ALLOWED_EXTENSIONS['audio']`, SUB_FOLDERS + audio dir, icon 🎵, `<audio>` player
### 6.2 HEIC Support — `pillow-heif` register guarded, lightbox ใช้ thumb แทน original
### 6.3 Duplicate Detection — `files.file_hash` (SHA-256), hash ระหว่าง merge chunks, policy reject/allow
### 6.4 Share Link — model `FileShare`, routes `/share/create`, `/s/<token>`, `/s/<token>/download`, `/share/revoke`

---

## 7. Phase 3 — ระบบช่วยเหลือ Admin (ยังไม่อิมพลิเมนต์ในรอบนี้)

### 7.1 Admin Log Viewer — `GET /admin/logs?level=&lines=500` อ่าน tail ของ activity.log
### 7.2 Storage Analytics — `GET /admin/stats` bar chart ด้วย CSS ล้วน
### 7.3 Session Timeout / Remember Me — idle check ใน `before_request` + `session.permanent`

---

## 8. ลำดับงานสำหรับ Building Agent

| Step | งาน | 依赖 | ทดสอบยืนยัน |
|------|-----|------|--------------|
| 0.1 | Extract `base_visible_query`, `purge_record`, `validate_password` + refactor routes เดิมให้เรียก helper | — | พฤติกรรมเดิมทุก route ไม่เปลี่ยน |
| 0.2 | `ensure_schema()` + config ใหม่ทั้งหมด | — | รันกับ DB เก่าแล้ว column/index ถูกเติม |
| 1.1 | Pagination + `/api/files` + Load More | 0.1 | 5k files โหลดเร็ว |
| 1.2 | Batch endpoints + checkbox UI + ZIP | 0.1, 0.2 | ลบ/restore/zip หลายไฟล์ได้ |
| 1.3 | `/stream` + video thumb (opencv) + lightbox modal | — | seek วิดีโอบนมือถือได้ |
| 1.4 | Cleanup scheduler + `/admin/cleanup/run` | 0.1 (purge_record) | ถังขยะ/temp/zip ถูกเก็บ |
| 1.5 | Password policy 4 จุด | 0.1 | รหัสอ่อนโดนปฏิเสธ |
| 1.6 | Clipboard → DB | 0.2 | restart แล้ว clipboard ยังอยู่ |

**Dependency เพิ่มใน `requirements.txt`:** `opencv-python-headless` (import แบบ guarded — ถ้า install ไม่ได้ระบบยังรันได้ แค่ไม่มี video thumbnail)

---

## 9. ความเสี่ยงและการรับมือ

| ความเสี่ยง | ผลกระทบ | การรับมือ |
|------------|----------|-----------|
| SQLite lock ระหว่าง cleanup ชนกับ upload | write ล้มเหลว | commit เป็นชุดเล็ก, เปิด WAL mode ใน `ensure_schema()` |
| Cleanup รันซ้ำจากหลาย worker | CPU เปล่า (ไม่พัง — idempotent) | marker file best-effort |
| ZIP ใหญ่จน disk เต็ม | server ล่ม | cap `ZIP_MAX_TOTAL_BYTES` + ตรวจ `shutil.disk_usage` ก่อนสร้าง |
| Werkzeug เก่าไม่รองรับ Range | seek วิดีโอไม่ได้ | เช็ค version ≥ 2.2; ถ้าต่ำกว่า implement Range parse เองใน `/stream` |
| CSRF บล็อก JSON endpoint | batch/share ใช้ไม่ได้ | ฝัง `X-CSRFToken` จาก template ทุก fetch |
| Regression ฟีเจอร์เดิม | ระบบเดิมพัง | Step 0.1 refactor ต้องไม่เปลี่ยนพฤติกรรม — ทดสอบ route เดิมครบก่อนขึ้นฟีเจอร์ใหม่ |

---

## 10. Acceptance Checklist รวม

- [ ] ทุก listing route โหลดได้ที่ 5,000 ไฟล์โดยไม่โหลดทั้งหมดในครั้งเดียว
- [ ] เลือกหลายไฟล์ → ลบ / restore / ลบถาวร / ZIP ได้จากทั้ง all-files, gallery, recycle-bin
- [ ] เล่นวิดีโอในเว็บ + seek ได้บน Android/iOS
- [ ] ไฟล์ถังขยะอายุเกิน 30 วันถูกลบอัตโนมัติ, temp chunks ถูกเก็บกวาด
- [ ] รหัสผ่านใหม่ต้องผ่าน policy 8+ ตัวอักษรผสมตัวเลข
- [ ] Clipboard อยู่รอดหลัง restart และถูกต้องแม้รัน gunicorn -w 2
- [ ] HTTPS mode (`USE_HTTPS=1`) ยังทำงานได้ครบทุกฟีเจอร์ใหม่

---

# 📦 Phase 4 — Operational Hardening (2026-08-26)

> จุดเน้น: ความทนทานเชิง operation ไม่ใช่ฟีเจอร์ใหม่ | ตัดสินใจแล้วว่า **คงใช้ Flask** (ดู §A1)

## A. Architecture Decision Record

### A1. Flask vs FastAPI → **คงใช้ Flask**
- เป็น server-rendered app (Jinja) — จุดแข็งของ Flask; JSON API มีจุดเดียว (`/api/files`)
- Concurrency ระดับ LAN (~5-10 users) threaded server เกินพอ; bottleneck จริงคือ WiFi/disk
- ต้นทุน migration (rewrite ~1,850 บรรทัด + CSRF/rate-limit/test suite) สูงโดย user ไม่เห็น benefit
- พิจารณา FastAPI ใหม่เมื่อ: รีบิลด์เป็น SPA/mobile backend, ต้องการ WebSocket หนัก, scale ร้อย users

## B. งานตามแผน Phase 4

| # | งาน | รายละเอียด |
|---|-----|------------|
| 4.1 | Production WSGI server | เปลี่ยนจาก Werkzeug dev server → **Cheroot** (production-grade, รองรับ SSL บน Windows; gunicorn ใช้ไม่ได้บน Windows) + fallback หาก cheroot ไม่มี |
| 4.2 | Log rotation | `activity.log` → RotatingFileHandler 10 MB × 5 ไฟล์ กันดิสก์เต็ม |
| 4.3 | Session cookie hardening | `SESSION_COOKIE_SECURE` (เมื่อ HTTPS), `SAMESITE=Lax`, `HTTPONLY=True` |
| 4.4 | Health endpoint | `GET /health` (public) — สถานะ DB, disk free, uptime check |
| 4.5 | Test suite เข้า repo | ย้าย smoke test (72 checks) → `tests/smoke_test.py` รันด้วย `.venv` python ได้จากใน repo |
| 4.6 | Backup tool | `backup.py` — zip `cloud.db` + `activity.log` (+`--with-uploads`) ไป `backups/`, เก็บ 14 ชุดล่าสุด |

## C. Phase 5 Backlog (ยังไม่ทำ — ลำดับถัดไป)

1. แยก `app.py` เป็น Blueprints (auth/files/admin/services) — ลดขนาดไฟล์ ~1,850 บรรทัด
2. Thumbnail generation เป็น background queue ให้ upload ตอบไวขึ้น
3. Alembic migration แทน hand-rolled `ensure_schema()` ถ้า schema โตต่อ
4. จำ Dark Mode ถาวร (cookie/localStorage แทน session)
5. Filter ตามช่วงวันที่/ขนาดไฟล์ในหน้า listing
6. Windows Service / Task Scheduler auto-start แทน manual bat
