import sys, os, io, shutil, tempfile, time, zipfile

PROJECT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT)

TMP = tempfile.mkdtemp(prefix="windy_smoke_")
os.environ["WINDY_SECRET_KEY"] = "smoke-test-secret"

import config
config.Config.SQLALCHEMY_DATABASE_URI = "sqlite:///" + os.path.join(TMP, "test.db").replace("\\", "/")
config.Config.UPLOAD_FOLDER = os.path.join(TMP, "uploads")
config.Config.THUMBNAIL_FOLDER = os.path.join(TMP, "thumbnails")
config.Config.TEMP_FOLDER = os.path.join(TMP, "uploads", "temp")

import app as appmod
app = appmod.app
app.config["WTF_CSRF_ENABLED"] = False
app.config["TESTING"] = True

FAILS = []
def check(cond, msg):
    print(f"[{'PASS' if cond else 'FAIL'}] {msg}")
    if not cond:
        FAILS.append(msg)

c = app.test_client()

r = c.post("/login", data={"username": "admin@windyprivatecloud.local", "password": "admin"})
check(r.status_code == 302 and "/setup-phone" in r.headers.get("Location", ""), "admin login redirects to setup-phone")

r = c.post("/setup-phone", data={"backup_password": "0999999999", "email": ""})
check(r.status_code == 302, "setup-phone completes")

from PIL import Image
def png_bytes():
    buf = io.BytesIO()
    Image.new("RGB", (20, 20), (200, 30, 30)).save(buf, format="PNG")
    return buf.getvalue()

r = c.post("/upload", data={"file": (io.BytesIO(png_bytes()), "test.png")})
check(r.status_code == 302, "upload png (redirect)")
r = c.post("/upload", data={"file": (io.BytesIO(b"\x00\x01" * 500), "fake.mp4")})
check(r.status_code == 302, "upload fake mp4 graceful")
r = c.post("/upload", data={"file": (io.BytesIO(b"hello text file"), "note.txt")})
check(r.status_code == 302, "upload txt")

r = c.get("/api/files")
data = r.get_json()
check(r.status_code == 200 and data["total"] == 3 and data["has_next"] is False,
      f"/api/files lists 3 (got {data['total']})")
by_name = {f["name"]: f for f in data["files"]}
check(all(n in by_name for n in ("test.png", "fake.mp4", "note.txt")), "all names present")
img_id, vid_id, txt_id = by_name["test.png"]["id"], by_name["fake.mp4"]["id"], by_name["note.txt"]["id"]

r = c.get("/api/files?category=images")
check(r.get_json()["total"] == 1, "category filter images")
r = c.get("/api/files?q=test")
check(r.get_json()["total"] == 1, "q filter")

for path in ("/", "/all-files", "/gallery", "/search?q=test"):
    r = c.get(path)
    check(r.status_code == 200, f"GET {path} renders")

r = c.get(f"/stream/{vid_id}")
check(r.status_code == 200 and r.content_type == "video/mp4", f"stream mimetype ({r.content_type})")
r2 = c.get(f"/stream/{vid_id}", headers={"Range": "bytes=0-9"})
check(r2.status_code == 206, f"range request 206 (got {r2.status_code})")

r = c.get(f"/thumbnail/{img_id}")
check(r.status_code == 200, "thumbnail image served")

r = c.post("/files/batch-delete", json={"ids": [vid_id]})
d = r.get_json()
check(d["processed"] == 1 and d["failed"] == [], "batch delete mp4")
r = c.get("/recycle-bin")
check(b"fake.mp4" in r.data, "recycle bin shows deleted file")

r = c.post("/files/batch-restore", json={"ids": [vid_id]})
check(r.get_json()["processed"] == 1, "batch restore mp4")

r = c.post("/files/batch-permanent-delete", json={"ids": [txt_id]})
check(r.get_json()["processed"] == 1, "batch permanent delete txt")
names = [f["name"] for f in c.get("/api/files").get_json()["files"]]
check("note.txt" not in names, "purged file gone from listing")

r = c.get(f"/download-zip?ids={img_id},{vid_id}")
check(r.status_code == 200 and r.data[:2] == b"PK", "zip download returns archive")
zf = zipfile.ZipFile(io.BytesIO(r.data))
check(sorted(zf.namelist()) == ["fake.mp4", "test.png"], f"zip contents ({zf.namelist()})")

with app.app_context():
    appmod.set_setting("ZIP_MAX_TOTAL_MB", "0")
r = c.get(f"/download-zip?ids={img_id}")
check(r.status_code == 413, "zip over cap rejected 413")
with app.app_context():
    appmod.set_setting("ZIP_MAX_TOTAL_MB", "4096")

c.get("/logout")
r = c.post("/register", data={"email": "weak@x.local", "password": "abc1",
                              "confirm_password": "abc1", "backup_password": "0999999999"})
check(b"at least 8" in r.data, "register weak password blocked")
r = c.post("/register", data={"email": "u2@x.local", "password": "goodpass123",
                              "confirm_password": "goodpass123", "backup_password": "0999999999"})
check(r.status_code == 302, "register strong password ok")

r = c.post("/login", data={"username": "admin@windyprivatecloud.local", "password": "admin"})
check(r.status_code == 302, "admin re-login for clipboard/cleanup tests")

r = c.post("/clipboard", json={"content": "hello clip"})
check(r.get_json().get("status") == "ok", "clipboard set")
r = c.get("/clipboard")
check(r.get_json()["content"] == "hello clip", "clipboard get roundtrip")

old_dir = os.path.join(appmod.TEMP_BASE, "oldsession")
os.makedirs(old_dir, exist_ok=True)
with open(os.path.join(old_dir, "chunk_0"), "w") as f:
    f.write("x")
old_t = time.time() - 48 * 3600
os.utime(old_dir, (old_t, old_t))
with app.app_context():
    stats = appmod.cleanup_once()
check(isinstance(stats, dict) and stats["temp_dirs_removed"] >= 1 and not os.path.exists(old_dir),
      f"cleanup removes old temp dirs ({stats})")

r = c.post("/admin/cleanup/run")
check(r.status_code == 302, "admin cleanup run redirects")

c.get("/logout")
r = c.post("/login", data={"username": "u2@x.local", "password": "goodpass123"})
check(r.status_code == 302, "u2 login")
r = c.post("/upload", data={"file": (io.BytesIO(b"user2 file"), "u2.txt")})
check(r.status_code == 302, "u2 upload")
d = c.get("/api/files").get_json()
check(d["total"] == 1 and d["files"][0]["name"] == "u2.txt", "u2 sees only own files")

r = c.post("/files/batch-delete", json={"ids": [img_id]})
d = r.get_json()
check(d["processed"] == 0 and d["failed"] and d["failed"][0]["reason"] == "forbidden",
      "u2 cannot delete admin file")
r = c.get(f"/download-zip?ids={img_id}")
check(r.status_code == 404, "zip filters foreign files (404)")
r = c.get(f"/download/{img_id}")
check(r.status_code == 403, "direct download foreign file 403")

# ===== PHASE 2 TESTS =====
c.get("/logout")
r = c.post("/login", data={"username": "admin@windyprivatecloud.local", "password": "admin"})
check(r.status_code == 302, "admin login for phase2 tests")

r = c.post("/upload", data={"file": (io.BytesIO(b"ID3fakeaudiocontent"), "song.mp3")})
check(r.status_code == 302, "upload mp3")
d = c.get("/api/files?category=audio").get_json()
check(d["total"] == 1 and d["files"][0]["name"] == "song.mp3", "mp3 categorized as audio")

before = c.get("/api/files").get_json()["total"]
r = c.post("/upload", data={"file": (io.BytesIO(png_bytes()), "test-copy.png")})
after = c.get("/api/files").get_json()["total"]
check(before == after, f"duplicate upload rejected ({before} -> {after})")

r = c.post("/upload", data={"file": (io.BytesIO(b"\x00\x00\x00\x18ftypheic"), "photo.heic")})
check(r.status_code == 302, "upload heic")
img_names = [f["name"] for f in c.get("/api/files?category=images").get_json()["files"]]
check("photo.heic" in img_names, "heic categorized as image")

test_fid = [f for f in c.get("/api/files?category=images").get_json()["files"] if f["name"] == "test.png"][0]["id"]
r = c.post("/share/create", json={"file_id": test_fid, "days": 7})
sd = r.get_json()
check(r.status_code == 200 and "/s/" in sd.get("url", ""), f"share create returns url")
token = sd["url"].rstrip("/").split("/")[-1]

r = c.get(f"/s/{token}")
check(r.status_code == 200 and b"test.png" in r.data, "public share view renders")

r = c.get(f"/s/{token}/download")
check(r.status_code == 200 and r.data[:4] == png_bytes()[:4], "shared download works")
c.get(f"/s/{token}/download")

with app.app_context():
    sh = appmod.FileShare.query.filter_by(token=token).first()
    check(sh.download_count == 2, f"download count tracked ({sh.download_count})")
    sid = sh.id

r = c.post("/share/revoke", json={"share_id": sid})
check(r.get_json().get("ok") is True, "share revoke")
r = c.get(f"/s/{token}")
check(r.status_code == 410, "revoked link returns 410")
r = c.get(f"/s/{token}/download")
check(r.status_code == 410, "revoked download blocked 410")

# ===== PHASE 3 TESTS =====
r = c.get("/admin/logs")
check(r.status_code == 200 and b"Activity Logs" in r.data, "admin logs page renders")
check(b"UPLOAD SUCCESS" in r.data or b"Logged in" in r.data, "logs contain entries")
r = c.get("/admin/logs?level=error")
check(r.status_code == 200, "admin logs error filter renders")
r = c.get("/admin/stats")
check(r.status_code == 200 and b"Storage Analytics" in r.data, "admin stats page renders")

c.get("/logout")
c.post("/login", data={"username": "u2@x.local", "password": "goodpass123"})
check(c.get("/admin/logs").status_code == 403, "non-admin blocked from logs")
check(c.get("/admin/stats").status_code == 403, "non-admin blocked from stats")

with c.session_transaction() as sess:
    sess['last_active'] = time.time() - (app.config['SESSION_IDLE_MINUTES'] * 60) - 10
r = c.get("/")
check(r.status_code == 302 and "/login" in r.headers.get("Location", ""), "idle session expired -> login")

r = c.post("/login", data={"username": "admin@windyprivatecloud.local", "password": "admin", "remember": "on"})
check(r.status_code == 302, "login with remember me")
perm = None
with c.session_transaction() as sess:
    perm = sess.permanent
check(perm is True, f"session permanent enabled ({perm})")

# ===== ADMIN CONSOLE TESTS =====
r = c.get("/admin")
check(r.status_code == 200 and b"Admin Console" in r.data, "admin console renders")
r = c.get("/admin/settings")
check(r.status_code == 200 and b"System Settings" in r.data, "settings page renders")

def post_settings(**overrides):
    payload = {"PASSWORD_MIN_LENGTH": "8", "RECYCLE_RETENTION_DAYS": "30",
               "TEMP_CHUNK_MAX_AGE_HOURS": "24", "CLEANUP_INTERVAL_MINUTES": "60",
               "ZIP_MAX_TOTAL_MB": "4096", "DUPLICATE_POLICY": "reject",
               "SESSION_IDLE_MINUTES": "120"}
    payload.update(overrides)
    return c.post("/admin/settings", data=payload)

r = post_settings(PASSWORD_MIN_LENGTH="10")
check(r.status_code == 302, "save settings (min length 10)")
c.get("/logout")
r = c.post("/register", data={"email": "shortpw@x.local", "password": "abcd1234",
                              "confirm_password": "abcd1234", "backup_password": "0999999999"})
check(b"at least 10" in r.data, "8-char password rejected when min=10")

c.post("/login", data={"username": "admin@windyprivatecloud.local", "password": "admin"})
post_settings(DUPLICATE_POLICY="allow")
before = c.get("/api/files").get_json()["total"]
c.post("/upload", data={"file": (io.BytesIO(png_bytes()), "dup-allowed.png")})
after = c.get("/api/files").get_json()["total"]
check(after == before + 1, f"duplicate allowed when policy=allow ({before} -> {after})")

post_settings(DUPLICATE_POLICY="reject")
before = c.get("/api/files").get_json()["total"]
c.post("/upload", data={"file": (io.BytesIO(png_bytes()), "dup-rejected.png")})
after = c.get("/api/files").get_json()["total"]
check(after == before, f"duplicate rejected again after restore ({before} -> {after})")

c.get("/logout")
c.post("/login", data={"username": "u2@x.local", "password": "goodpass123"})
check(c.get("/admin").status_code == 403, "non-admin blocked from console")
check(c.get("/admin/settings").status_code == 403, "non-admin blocked from settings")

print()
if FAILS:
    print(f"RESULT: {len(FAILS)} FAILED")
    for f in FAILS:
        print(" -", f)
    sys.exit(1)
print("RESULT: ALL TESTS PASSED")
shutil.rmtree(TMP, ignore_errors=True)
