# Windy Private Cloud — Private Cloud for LAN

![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg) ![Python](https://img.shields.io/badge/Python-3.12-blue.svg) ![CI](https://github.com/worakorn-prince/windy-private-cloud/actions/workflows/ci.yml/badge.svg) ![Release](https://img.shields.io/github/v/release/worakorn-prince/windy-private-cloud)

> **A private cloud for your LAN** — transfer files between phone ↔ PC directly, with no external intermediary and no mobile data, at the maximum speed your WiFi allows.

## 📸 Preview

![Windy Private Cloud](assets/windy-private-cloud.png)

---

## ✨ Features

| Feature | Description |
|---------|-------------|
| **🏷️ Tier System** | 4 membership tiers (Admin, Partner, Family, General), each with different capacity and permissions |
| **📁 Private Folders** | Everyone's files are separated by user; you can't see others' files (except Admin/Partner) |
| **📱 QR Code Connect** | Scan and land on the web page instantly — no need to type the IP |
| **📤 Drag & Drop** | Drag files straight onto the web page |
| **📊 Progress Bar** | Real-time upload percentage |
| **🧩 Chunk Upload** | Split large files into chunks; resume after a dropped connection |
| **🖼️ Thumbnail** | Automatic image previews without loading the original every time |
| **🗂️ File Categories** | Images / Videos / Others sorted automatically |
| **♻️ Recycle Bin** | Deleted files go to trash and can be restored (auto-expired after 30 days) |
| **☑️ Batch Operations** | Select multiple files to delete / restore / download as ZIP in one go |
| **🎬 Video Streaming** | Play videos in the browser with seek (Range Request) + automatic thumbnails |
| **📄 Pagination** | Load files in batches (Load More), smooth even with thousands of files |
| **🧹 Auto Cleanup** | Automatically purges expired trash, leftover temp chunks, and old ZIPs every hour |
| **🎵 Audio Category** | Music/audio files get their own category and play in the browser |
| **🍎 HEIC Support** | iPhone photos (.heic) get automatic thumbnails |
| **👯 Duplicate Detection** | Detects duplicates via SHA-256 at upload time, saving space |
| **🔗 Share Link** | Create a public share link with an expiry date + revoke support |
| **📜 Admin Log Viewer** | View the activity log in the browser, filterable by level |
| **📊 Storage Analytics** | Per-user / per-category usage charts + a Cleanup button |
| **⏰ Session Security** | Auto logout when idle + Remember Me for 30 days |
| **🔍 Search** | Search files by name |
| **📝 Text Share** | Share text/links between phone and PC |
| **📋 Cloud Clipboard** | Copy on phone → Paste on PC |
| **📱 PWA** | "Add to Home Screen" on mobile |
| **🌓 Dark Mode** | Toggle dark/light mode |
| **📶 System Tray** | Shows IP + QR Code in the taskbar |
| **⚙️ Admin Dashboard** | Manage users, change tier/quota/password |
| **🖥️ Admin Console** | Central admin hub (`/admin`) — Dashboard, Users, Stats, Logs, Settings in one place |
| **🔧 Runtime Settings** | Change system settings via the web (retention, cleanup, password policy, ZIP cap, etc.) — no `.env` edit, no restart needed |
| **🔒 Security** | Password hashing, rate limiting, CSRF, path traversal protection |
| **🔐 HTTPS** | Supports SSL/TLS self-signed cert to prevent LAN eavesdropping |

---

## 🏷️ Membership Tiers (Tier System)

| Tier | Capacity | Permissions | Notes |
|------|----------|-------------|-------|
| **Admin** | ∞ Unlimited | Sees all files, can manage users | Only Admin can assign |
| **Partner** | ∞ Unlimited | Sees all files | Only Admin can assign |
| **Family** | 5 GB | Sees only own files | Default for family |
| **General** | 2 GB | Sees only own files | **Default for new users** |

> Uploaded files have **no size limit**, as long as they don't exceed the assigned quota.

---

## 🚀 Getting Started

### 1. Create a Virtual Environment and install dependencies

```bash
py -3 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

> **Note:** Or just double-click `start_server.bat` — the script creates the venv and installs dependencies automatically if missing.

### 2. Configure Environment Variables (important!)

Copy `.env.example` to `.env` and edit it:

```bash
copy .env.example .env
```

Edit `.env`:
```
WINDY_SECRET_KEY=your-random-secret-key-here-change-me-now
USE_HTTPS=0                         # 1 = enable HTTPS, 0 = disable
```

### Optional settings — add to `.env`

| Variable | Default | Meaning |
|----------|---------|---------|
| `RECYCLE_RETENTION_DAYS` | 30 | Days before trash files are permanently deleted |
| `TEMP_CHUNK_MAX_AGE_HOURS` | 24 | Hours before leftover upload chunks are cleaned |
| `CLEANUP_INTERVAL_MINUTES` | 60 | Auto Cleanup run interval |
| `PASSWORD_MIN_LENGTH` | 8 | Minimum password length |
| `ZIP_MAX_TOTAL_BYTES` | 4 GB | Maximum total size of a ZIP download |

> Admins can trigger cleanup immediately from the Admin page (Cleanup button) or via `POST /admin/cleanup/run`

### 3. Run the server

#### Option 1: One-click script (recommended — Windows)
Double-click `start_server.bat` — **handles everything in one file**: create venv → install dependencies → check/create SSL cert automatically (if `USE_HTTPS=1`) → run server → open browser

- System Tray mode: run `start_server.bat tray`

#### Option 2: Flask (development/testing)
```bash
.venv\Scripts\activate
python run.py
```

#### Option 3: Production server
```bash
.venv\Scripts\python.exe run.py
```
> `run.py` uses **Cheroot** (a production WSGI server with SSL support on Windows) automatically — no extra setup needed
> Note: gunicorn **does not work on Windows** — do not use the gunicorn command on a Windows machine

### 🧰 Additional tools

| Command | Purpose |
|---------|---------|
| `.venv\Scripts\python.exe backup.py` | Backup DB + log → `backups/` (keeps latest 14 sets) |
| `.venv\Scripts\python.exe backup.py --with-uploads` | Backup including all user files |
| `.venv\Scripts\python.exe tests\smoke_test.py` | Run the system test suite (72 checks) |
| `GET /health` | Health check (JSON: db/disk/https status) |

#### Option 4: System Tray (Windows)
```bash
.venv\Scripts\python tray_app.py
```

### 4. Connect from your phone

1. Open the phone browser
2. Go to `http://<PC-IP>:5000` (or `https://` if HTTPS is enabled)
3. Or scan the QR Code on the `/connect-qr` page

### 4.5 Back-office (for Admins — separate from the main site)

- URL: `http(s)://<IP>:5001` — **login with an Admin account only**
- Full management: Dashboard, Users (create/edit/delete), Storage Stats, Activity Logs, Settings
- Session is fully separate from the main site | open firewall port **5001** too if accessing from another machine

### 5. First Admin login

- **Email:** `admin@windyprivatecloud.local`
- **Password:** `admin`
- The system will force you to set a **phone number** before use

---

## 🗂️ Project Structure

```
windy-private-cloud/
│
├── app.py                    # Main app (Flask)
├── config.py                 # Configuration
├── run.py                    # Entry point
├── tray_app.py               # System Tray for Windows
├── generate_cert.py          # Generate self-signed SSL certificate
├── start_server.bat          # Launcher script (Windows) — auto-creates venv
├── requirements.txt          # Dependencies
├── .venv/                    # Virtual Environment
├── .env                      # Environment variables
├── .env.example              # Example .env
│
├── activity.log              # Activity log
├── instance/cloud.db         # SQLite Database
│
├── uploads/                  # User-uploaded files (separated by user)
│   ├── 1/                    # User ID 1 (Admin)
│   │   ├── images/
│   │   ├── videos/
│   │   └── others/
│   ├── 2/                    # User ID 2
│   │   ├── images/
│   │   ├── videos/
│   │   └── others/
│   └── temp/                 # Temporary files during chunk upload
│
├── thumbnails/               # Thumbnails (separated by user)
│
├── static/                   # Static files
│   ├── manifest.json         # PWA manifest
│   ├── icons/                # PWA icons
│   └── connect_qr.png        # Latest QR Code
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
    ├── admin_users.html        # User management (Admin)
    └── admin_edit_user.html    # Edit user (Admin)
```

---

## 🔒 Security for LAN

Even on a LAN there are risks from others on the same network; this system handles them:

- ✅ **Secret Key** from environment variable (not hardcoded)
- ✅ **Password Policy** at least 8 characters mixing letters + numbers
- ✅ **Password Hashing** with `werkzeug.security`
- ✅ **Rate Limiting** 5 per minute per IP (brute-force protection)
- ✅ **CSRF Protection** on every POST form
- ✅ **Path Traversal Check** before deleting/downloading files
- ✅ **Security Headers** (X-Content-Type-Options, X-Frame-Options, etc.)

## 🔐 Enabling HTTPS (SSL/TLS)

HTTPS prevents eavesdropping of in-transit data such as passwords and uploaded/downloaded files within the same network.

### How to enable

1. **Create a self-signed certificate** (choose one):
   ```bash
   python generate_cert.py
   ```
   Or run openssl directly:
   ```bash
   openssl req -x509 -newkey rsa:2048 -keyout ssl/key.pem -out ssl/cert.pem -days 3650 -nodes -subj "/C=TH/O=WindyPrivateCloud/CN=localhost"
   ```

2. **Enable USE_HTTPS in `.env`**:
   ```
   USE_HTTPS=1
   ```

3. **Run the server** (as before):
   ```bash
   python run.py
   ```

### Notes

- **Self-signed cert** → the browser warns "Not Secure"; click **Advanced → Proceed** (safe for LAN)
- **Adhoc cert** → if there is no cert in `ssl/`, the system creates a temporary cert automatically (but it changes on every restart)
- **HTTP → HTTPS redirect** → not automatic; use HTTPS only
- **Port 5000** → open 5000/TCP (HTTP) and the same port for HTTPS

### ✨ Removing the certificate warning (Local Trusted CA)

The system creates its **own Root CA** and issues a server certificate covering `localhost` + `127.0.0.1` + **LAN IP automatically** — install the CA once and the warning disappears for good:

**Windows (server machine):**
```bash
start_server.bat trust
```
Then restart the browser → no more warnings.

**Phone:** open the browser at `http://<IP>:5000/static/windy-private-cloud-root.crt` and install it:
- **iOS:** Download → Settings → Profile Downloaded → Install → then Settings → General → About → **Certificate Trust Settings** → toggle on Windy Private Cloud Root CA
- **Android:** Settings → Security → **Install a certificate** → CA certificate → select the downloaded file

> 💡 If the PC's IP changes, just re-run `start_server.bat` — the system detects it and re-issues the cert automatically (same CA, no need to reinstall on any device)

---

## 📱 Using on Mobile

1. Open Safari (iOS) or Chrome (Android)
2. Go to the PC's URL
3. Tap **Share → Add to Home Screen**
4. Use it like a native app!

---

## 🐛 Troubleshooting

| Problem | Fix |
|---------|-----|
| Phone can't connect | Check that PC and phone are on the same WiFi |
| Firewall blocks | Open port 5000 in Windows Firewall (both HTTP and HTTPS) |
| Browser warns "Not Secure" | Normal for self-signed cert — click Advanced → Proceed |
| IP changed | Use the QR Code on `/connect-qr`; it regenerates for the current IP |
| Can't upload files | Check that the quota may be full (`/api/stats`) |
| Forgot password | Use "Forgot Password", enter the email + phone number you set |

---

## 📚 Additional Guides

- **[USER_GUIDE.md](USER_GUIDE.md)** — user guide for end users
- **[ADMIN_GUIDE.md](ADMIN_GUIDE.md)** — admin guide for administrators

---

## 📜 License

Released under the [MIT License](LICENSE). Copyright (c) 2026 worakorn-prince.

## 🤝 Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for details.

## 🔐 Security

Found a vulnerability? Please report it according to [SECURITY.md](SECURITY.md) (do not open a public issue).

---

> **Windy Private Cloud** — built with ❤️ for fast and secure file transfer over your LAN.
