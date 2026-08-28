import os
import re
import sys
import time
import uuid
import shutil
import hashlib
import zipfile
import threading
import mimetypes
import secrets
import socket
import logging
from logging.handlers import RotatingFileHandler
from datetime import datetime, timedelta
from pathlib import Path

from flask import Flask, render_template, request, redirect, url_for, send_from_directory, send_file, session, jsonify, flash
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
from flask_sqlalchemy import SQLAlchemy
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_wtf.csrf import CSRFProtect
from PIL import Image
import qrcode
from dotenv import load_dotenv

load_dotenv()

USE_HTTPS = os.environ.get('USE_HTTPS', '0') == '1'

try:
    import cv2
except ImportError:
    cv2 = None

try:
    from pillow_heif import register_heif_opener
    register_heif_opener()
    HEIF_OK = True
except ImportError:
    HEIF_OK = False

# ============================================================
# APP & CONFIG
# ============================================================
app = Flask(__name__)
app.config.from_object('config.Config')

app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
if USE_HTTPS:
    app.config['SESSION_COOKIE_SECURE'] = True

UPLOAD_BASE = app.config['UPLOAD_FOLDER']
THUMB_BASE = app.config['THUMBNAIL_FOLDER']
TEMP_BASE = app.config['TEMP_FOLDER']
SUB_FOLDERS = app.config['SUB_FOLDERS']
THUMB_SIZE = app.config['THUMB_SIZE']

for folder in [UPLOAD_BASE, THUMB_BASE, TEMP_BASE] + [os.path.join(UPLOAD_BASE, f) for f in SUB_FOLDERS]:
    os.makedirs(folder, exist_ok=True)

# ============================================================
# EXTENSIONS
# ============================================================
db = SQLAlchemy(app)
csrf = CSRFProtect(app)
limiter = Limiter(
    app=app,
    key_func=get_remote_address,
    default_limits=["500 per day", "100 per hour"],
    storage_uri=app.config['RATELIMIT_STORAGE_URL']
)

# ============================================================
# DATABASE MODELS
# ============================================================
class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    backup_password_hash = db.Column(db.String(255), nullable=True)
    tier = db.Column(db.String(20), default='general')  # admin, partner, family, general
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    phone_setup_required = db.Column(db.Boolean, default=False)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def set_backup_password(self, password):
        self.backup_password_hash = generate_password_hash(password)
    
    def check_backup_password(self, password):
        return check_password_hash(self.backup_password_hash, password)

    def get_quota_mb(self):
        """Return quota based on tier. 0 means unlimited."""
        if self.tier in ('admin', 'partner'):
            return 0
        elif self.tier == 'family':
            return 5120  # 5 GB
        else:  # general
            return 2048  # 2 GB

    def usage_mb(self):
        total = db.session.query(db.func.sum(FileRecord.size)).filter(
            FileRecord.user_id == self.id, FileRecord.is_deleted == False
        ).scalar() or 0
        return round(total / (1024 * 1024), 2)
    
    def is_admin(self):
        return self.tier == 'admin'
    
    def can_see_all_files(self):
        return self.tier in ('admin', 'partner')

class FileRecord(db.Model):
    __tablename__ = 'files'
    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(255), nullable=False)
    original_name = db.Column(db.String(255))
    category = db.Column(db.String(50))
    size = db.Column(db.Integer, default=0)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    user = db.relationship('User', backref='files')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    path = db.Column(db.String(500))
    is_deleted = db.Column(db.Boolean, default=False)
    deleted_at = db.Column(db.DateTime)
    file_hash = db.Column(db.String(64), nullable=True)

class ClipboardEntry(db.Model):
    __tablename__ = 'clipboard_entries'
    id = db.Column(db.Integer, primary_key=True)
    user_email = db.Column(db.String(120), unique=True, nullable=False)
    content = db.Column(db.Text, default='')
    updated_at = db.Column(db.DateTime, default=datetime.utcnow)

class FileShare(db.Model):
    __tablename__ = 'file_shares'
    id = db.Column(db.Integer, primary_key=True)
    file_id = db.Column(db.Integer, db.ForeignKey('files.id'))
    owner_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    token = db.Column(db.String(64), unique=True, nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    expires_at = db.Column(db.DateTime, nullable=True)
    revoked = db.Column(db.Boolean, default=False)
    download_count = db.Column(db.Integer, default=0)

class AppSetting(db.Model):
    __tablename__ = 'app_settings'
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(64), unique=True, nullable=False, index=True)
    value = db.Column(db.String(255), nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow)

# Runtime-editable settings (Admin Console overrides config.py without restart)
EDITABLE_SETTINGS = [
    {'key': 'RECYCLE_RETENTION_DAYS', 'label': 'Recycle Bin retention (days)', 'type': 'int', 'min': 1, 'max': 365,
     'hint': 'Files in Recycle Bin older than this are purged automatically'},
    {'key': 'TEMP_CHUNK_MAX_AGE_HOURS', 'label': 'Temp chunk max age (hours)', 'type': 'int', 'min': 1, 'max': 720,
     'hint': 'Unfinished chunk uploads are cleaned after this period'},
    {'key': 'CLEANUP_INTERVAL_MINUTES', 'label': 'Cleanup interval (minutes)', 'type': 'int', 'min': 5, 'max': 1440,
     'hint': 'How often the background cleanup job runs'},
    {'key': 'PASSWORD_MIN_LENGTH', 'label': 'Minimum password length', 'type': 'int', 'min': 4, 'max': 64,
     'hint': 'Applies to new passwords only (existing users unaffected)'},
    {'key': 'ZIP_MAX_TOTAL_MB', 'label': 'Max ZIP download size (MB)', 'type': 'int', 'min': 100, 'max': 1048576,
     'hint': 'Total size cap for batch ZIP downloads'},
    {'key': 'DUPLICATE_POLICY', 'label': 'Duplicate upload policy', 'type': 'select',
     'options': ['reject', 'allow'], 'hint': 'reject = block identical files, allow = save anyway'},
    {'key': 'SESSION_IDLE_MINUTES', 'label': 'Session idle timeout (minutes)', 'type': 'int', 'min': 5, 'max': 10080,
     'hint': 'Auto logout after this period of inactivity'},
]

_settings_cache = {}

def get_setting(key, default=None):
    """Read a runtime setting: DB override first, fallback to app.config. Cached 30s."""
    now = time.time()
    hit = _settings_cache.get(key)
    if hit and now - hit[1] < 30:
        return hit[0]
    val = app.config.get(key, default)
    try:
        row = AppSetting.query.filter_by(key=key).first()
        if row is not None:
            raw = row.value
            dflt = app.config.get(key, default)
            try:
                if isinstance(dflt, bool):
                    val = raw in ('1', 'true', 'True')
                elif isinstance(dflt, int):
                    val = int(raw)
                elif isinstance(dflt, float):
                    val = float(raw)
                else:
                    val = raw
            except (TypeError, ValueError):
                val = dflt
    except Exception:
        pass
    _settings_cache[key] = (val, now)
    return val

def set_setting(key, value):
    """Persist a runtime setting to DB and invalidate cache."""
    row = AppSetting.query.filter_by(key=key).first()
    if row:
        row.value = str(value)
        row.updated_at = datetime.utcnow()
    else:
        db.session.add(AppSetting(key=key, value=str(value)))
    db.session.commit()
    _settings_cache.pop(key, None)

def ensure_schema():
    """Lightweight SQLite migration: add missing columns/indexes to existing tables."""
    try:
        with db.engine.connect() as conn:
            cols = [row[1] for row in conn.execute(db.text('PRAGMA table_info(files)'))]
            if 'file_hash' not in cols:
                conn.execute(db.text('ALTER TABLE files ADD COLUMN file_hash VARCHAR(64)'))
                conn.commit()
            conn.execute(db.text('CREATE INDEX IF NOT EXISTS idx_files_user_hash ON files(user_id, file_hash)'))
            conn.execute(db.text('PRAGMA journal_mode=WAL'))
            conn.commit()
    except Exception as e:
        print(f"[SCHEMA] Migration check failed: {e}")

# Create tables + default user on first run
with app.app_context():
    db.create_all()
    ensure_schema()
    if not User.query.filter_by(email='admin@windyprivatecloud.local').first():
        u = User(email='admin@windyprivatecloud.local', tier='admin', phone_setup_required=True)
        u.set_password('admin')
        db.session.add(u)
        db.session.commit()

# ============================================================
# FOLDER HELPERS
# ============================================================
def get_user_upload_dir(user_id, category):
    return os.path.join(UPLOAD_BASE, str(user_id), category)

def get_user_thumb_dir(user_id, category):
    return os.path.join(THUMB_BASE, str(user_id), category)

def ensure_user_dirs(user_id):
    for cat in SUB_FOLDERS:
        os.makedirs(get_user_upload_dir(user_id, cat), exist_ok=True)
        os.makedirs(get_user_thumb_dir(user_id, cat), exist_ok=True)

# ============================================================
# LOGGING
# ============================================================
_log_handler = RotatingFileHandler('activity.log', maxBytes=10 * 1024 * 1024, backupCount=5, encoding='utf-8')
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S',
    handlers=[_log_handler]
)

def write_log(message, level='info'):
    try:
        user = session.get('username', 'Unknown')
    except RuntimeError:
        user = 'System'
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    log_msg = f"[{user}] {message}"
    if level == 'error':
        logging.error(log_msg)
        print(f"\033[91m[{timestamp}] ERROR:\033[0m {log_msg}")
    else:
        logging.info(log_msg)
        print(f"\033[94m[{timestamp}]\033[0m \033[92mACTION:\033[0m {log_msg}")

# ============================================================
# HELPERS
# ============================================================
def get_lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('10.255.255.255', 1))
        ip = s.getsockname()[0]
    except Exception:
        ip = '127.0.0.1'
    finally:
        s.close()
    return ip

def is_safe_path(base_path, target_path):
    real_base = os.path.realpath(base_path)
    real_target = os.path.realpath(target_path)
    return real_target.startswith(real_base)

def get_category(filename):
    ext = os.path.splitext(filename)[1].lower().lstrip('.')
    if ext in app.config['ALLOWED_EXTENSIONS']['images']:
        return 'images'
    if ext in app.config['ALLOWED_EXTENSIONS']['videos']:
        return 'videos'
    if ext in app.config['ALLOWED_EXTENSIONS'].get('audio', []):
        return 'audio'
    return 'others'

def create_thumbnail(image_path, thumb_path, category='images'):
    try:
        if category == 'videos':
            return create_video_thumb(image_path, thumb_path)
        with Image.open(image_path) as img:
            img.thumbnail(THUMB_SIZE)
            if thumb_path.lower().endswith(('.jpg', '.jpeg')) and img.mode in ('RGBA', 'LA', 'P'):
                img = img.convert('RGB')
            os.makedirs(os.path.dirname(thumb_path), exist_ok=True)
            img.save(thumb_path, optimize=True, quality=85)
        return True
    except Exception as e:
        write_log(f"Thumbnail failed for {image_path}: {e}", 'error')
        return False

def create_video_thumb(video_path, thumb_path):
    if cv2 is None:
        return False
    cap = None
    try:
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            return False
        cap.set(cv2.CAP_PROP_POS_MSEC, 1000)
        ok, frame = cap.read()
        if not ok:
            cap.set(cv2.CAP_PROP_POS_MSEC, 0)
            ok, frame = cap.read()
        if not ok:
            return False
        height, width = frame.shape[:2]
        max_w, max_h = THUMB_SIZE
        scale = min(max_w / width, max_h / height, 1.0)
        frame = cv2.resize(frame, (int(width * scale), int(height * scale)))
        frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        os.makedirs(os.path.dirname(thumb_path), exist_ok=True)
        Image.fromarray(frame).save(thumb_path, optimize=True, quality=85)
        return True
    except Exception as e:
        write_log(f"Video thumbnail failed for {video_path}: {e}", 'error')
        return False
    finally:
        if cap is not None:
            cap.release()

def get_user_usage_bytes(user_id):
    total = db.session.query(db.func.sum(FileRecord.size)).filter(
        FileRecord.user_id == user_id, FileRecord.is_deleted == False
    ).scalar() or 0
    return total

def get_file_icon(category):
    return {'images': '🖼️', 'videos': '🎬', 'audio': '🎵', 'others': '📄'}.get(category, '📄')

def generate_qr():
    ip = get_lan_ip()
    scheme = "https" if USE_HTTPS else "http"
    url = f"{scheme}://{ip}:5000"
    qr_path = os.path.join('static', 'connect_qr.png')
    os.makedirs('static', exist_ok=True)
    qr = qrcode.make(url)
    qr.save(qr_path)
    return url, qr_path

def base_visible_query(user, include_deleted=False):
    """FileRecord query scoped by user visibility (admin/partner see all)."""
    q = FileRecord.query.filter_by(is_deleted=include_deleted)
    if not user.can_see_all_files():
        q = q.filter_by(user_id=user.id)
    return q

def purge_record(record):
    """Permanently remove a file: physical file + thumbnail + DB row."""
    try:
        if os.path.exists(record.path):
            os.remove(record.path)
        thumb_dir = get_user_thumb_dir(record.user_id, record.category)
        thumb_name = get_thumb_name(record.filename, record.category)
        thumb = os.path.join(thumb_dir, thumb_name)
        if os.path.exists(thumb):
            os.remove(thumb)
        db.session.delete(record)
        db.session.commit()
        write_log(f"PERMANENTLY DELETED -> {record.filename}")
        return True
    except Exception as e:
        db.session.rollback()
        write_log(f"Delete failed: {e}", 'error')
        return False

def validate_password(password):
    """Return error message if password violates policy, else None."""
    min_len = int(get_setting('PASSWORD_MIN_LENGTH', 8))
    if len(password) < min_len:
        return f'Password must be at least {min_len} characters'
    if not re.search(r'[A-Za-z]', password) or not re.search(r'\d', password):
        return 'Password must contain both letters and numbers'
    return None

WEB_SAFE_THUMB_EXTS = ('.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp')

def get_thumb_name(filename, category):
    """Thumbnail filename: videos and non-web-safe images (e.g. HEIC) become stem.jpg."""
    if category == 'videos':
        return os.path.splitext(filename)[0] + '.jpg'
    if category == 'images' and not filename.lower().endswith(WEB_SAFE_THUMB_EXTS):
        return os.path.splitext(filename)[0] + '.jpg'
    return filename

def hash_file(path, chunk_size=1024 * 1024):
    """SHA-256 of a file, streamed in chunks."""
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        while True:
            buf = f.read(chunk_size)
            if not buf:
                break
            h.update(buf)
    return h.hexdigest()

def find_duplicate(user_id, file_hash):
    """Return an existing non-deleted record with the same hash for this user."""
    if not file_hash:
        return None
    return FileRecord.query.filter(
        FileRecord.user_id == user_id,
        FileRecord.file_hash == file_hash,
        FileRecord.is_deleted == False
    ).first()

def parse_log_line(line):
    """Parse '2026-08-25 19:22:13 - INFO - [user] message' into a dict."""
    m = re.match(r'^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}) - (\w+) - \[(.*?)\] (.*)$', line)
    if m:
        return {'timestamp': m.group(1), 'level': m.group(2).lower(),
                'user': m.group(3), 'message': m.group(4)}
    return {'timestamp': '', 'level': 'info', 'user': '-', 'message': line}

def read_log_tail(max_lines=500):
    """Read the last N lines of activity.log without loading the whole file."""
    if not os.path.exists('activity.log'):
        return []
    try:
        with open('activity.log', 'rb') as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            chunk_size = 64 * 1024
            data = b''
            pos = size
            while pos > 0 and data.count(b'\n') <= max_lines:
                step = min(chunk_size, pos)
                pos -= step
                f.seek(pos)
                data = f.read(step) + data
            lines = data.decode('utf-8', errors='replace').strip().splitlines()
            return [parse_log_line(l) for l in lines[-max_lines:] if l.strip()]
    except Exception as e:
        write_log(f"Log tail read failed: {e}", 'error')
        return []

# ============================================================
# SECURITY HEADERS
# ============================================================
@app.after_request
def set_security_headers(response):
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'SAMEORIGIN'
    response.headers['X-XSS-Protection'] = '1; mode=block'
    response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
    if USE_HTTPS:
        response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
    if request.path.startswith('/download/') or request.path.startswith('/thumbnail/'):
        response.headers['Cache-Control'] = 'public, max-age=86400'
    return response

# ============================================================
# CONTEXT PROCESSORS
# ============================================================
@app.context_processor
def inject_globals():
    dark_mode = session.get('dark_mode', False)
    lan_ip = get_lan_ip()
    return dict(dark_mode=dark_mode, lan_ip=lan_ip, use_https=USE_HTTPS, get_file_icon=get_file_icon)

# ============================================================
# SESSION IDLE TIMEOUT
# ============================================================
@app.before_request
def session_idle_timeout():
    if request.path.startswith('/static'):
        return
    if session.get('logged_in'):
        now = time.time()
        last = session.get('last_active', now)
        idle_limit = int(get_setting('SESSION_IDLE_MINUTES', 120)) * 60
        if now - last > idle_limit:
            write_log("Session expired (idle timeout)")
            session.clear()
            return redirect(url_for('login'))
        session['last_active'] = now

# ============================================================
# AUTH ROUTES
# ============================================================
@app.route('/login', methods=['GET', 'POST'])
@limiter.limit("10 per minute")
def login():
    if session.get('logged_in'):
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        email = request.form.get('username', '').strip().lower()
        password = request.form.get('password', '')
        user = User.query.filter_by(email=email).first()
        
        if user and user.check_password(password):
            session['logged_in'] = True
            session['username'] = user.email
            session['user_id'] = user.id
            session['last_active'] = time.time()
            session.permanent = request.form.get('remember') == 'on'
            write_log(f"Logged in successfully from {request.remote_addr}")
            # Admin หรือ User ที่ยังไม่ได้ตั้งเบอร์โทร → บังคับตั้งก่อน
            if user.phone_setup_required or not user.backup_password_hash:
                return redirect(url_for('setup_phone'))
            return redirect(url_for('index'))
        
        write_log(f"Failed login attempt for email: {email} from {request.remote_addr}", 'error')
        flash('Invalid email or password', 'error')
    
    return render_template('login.html')

@app.route('/logout')
def logout():
    write_log("Logged out")
    session.clear()
    return redirect(url_for('login'))

@app.route('/register', methods=['GET', 'POST'])
@limiter.limit("5 per minute")
def register():
    if session.get('logged_in'):
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        confirm = request.form.get('confirm_password', '')
        backup = request.form.get('backup_password', '').strip()
        
        # Validation
        if not email or not password or not backup:
            flash('All fields are required', 'error')
            return render_template('register.html')
        
        if password != confirm:
            flash('Passwords do not match', 'error')
            return render_template('register.html')
        
        pw_error = validate_password(password)
        if pw_error:
            flash(pw_error, 'error')
            return render_template('register.html')
        
        # Backup password must be numeric (phone number)
        if not backup.isdigit() or len(backup) < 9:
            flash('Backup password must be a phone number (numbers only, min 9 digits)', 'error')
            return render_template('register.html')
        
        if User.query.filter_by(email=email).first():
            flash('Email already registered', 'error')
            return render_template('register.html')
        
        user = User(email=email, phone_setup_required=False)
        user.set_password(password)
        user.set_backup_password(backup)
        db.session.add(user)
        db.session.commit()
        
        write_log(f"New user registered: {email}")
        flash('Account created! Please login.', 'success')
        return redirect(url_for('login'))
    
    return render_template('register.html')

@app.route('/forgot-password', methods=['GET', 'POST'])
@limiter.limit("5 per minute")
def forgot_password():
    if session.get('logged_in'):
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        step = request.form.get('step', '1')
        email = request.form.get('email', '').strip().lower()
        backup = request.form.get('backup_password', '').strip()
        new_password = request.form.get('new_password', '')
        confirm = request.form.get('confirm_new_password', '')
        
        if step == '1':
            # Step 1: Verify email exists
            user = User.query.filter_by(email=email).first()
            if not user:
                flash('Email not found', 'error')
                return render_template('forgot_password.html', step='1')
            # Show step 2 with email pre-filled
            return render_template('forgot_password.html', step='2', email=email)
        
        elif step == '2':
            # Step 2: Verify backup password + set new password
            user = User.query.filter_by(email=email).first()
            if not user:
                flash('User not found', 'error')
                return render_template('forgot_password.html', step='1')
            
            if not user.check_backup_password(backup):
                flash('Phone number (backup password) does not match', 'error')
                return render_template('forgot_password.html', step='2', email=email)
            
            if new_password != confirm:
                flash('New passwords do not match', 'error')
                return render_template('forgot_password.html', step='2', email=email)
            
            pw_error = validate_password(new_password)
            if pw_error:
                flash(pw_error, 'error')
                return render_template('forgot_password.html', step='2', email=email)
            
            user.set_password(new_password)
            db.session.commit()
            write_log(f"Password reset for user: {email}")
            flash('Password reset successful! Please login.', 'success')
            return redirect(url_for('login'))
    
    return render_template('forgot_password.html', step='1')

@app.route('/setup-phone', methods=['GET', 'POST'])
def setup_phone():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    
    user = User.query.get(session['user_id'])
    if not user:
        session.clear()
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        backup = request.form.get('backup_password', '').strip()
        email = request.form.get('email', '').strip()
        
        if not backup.isdigit() or len(backup) < 9:
            flash('Backup password must be a phone number (numbers only, min 9 digits)', 'error')
            return render_template('setup_phone.html')
        
        user.set_backup_password(backup)
        if email:
            user.email = email
        user.phone_setup_required = False
        db.session.commit()
        
        write_log(f"Phone/backup password set for {user.email}")
        flash('Setup complete! You can now use the cloud.', 'success')
        return redirect(url_for('index'))
    
    return render_template('setup_phone.html', user=user)

@app.route('/change-password', methods=['GET', 'POST'])
@limiter.limit("10 per minute")
def change_password():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    
    user = User.query.get(session['user_id'])
    if not user:
        session.clear()
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        current = request.form.get('current_password', '')
        new_password = request.form.get('new_password', '')
        confirm = request.form.get('confirm_password', '')
        
        if not user.check_password(current):
            flash('Current password is incorrect', 'error')
            return render_template('change_password.html')
        
        if new_password != confirm:
            flash('New passwords do not match', 'error')
            return render_template('change_password.html')
        
        pw_error = validate_password(new_password)
        if pw_error:
            flash(pw_error, 'error')
            return render_template('change_password.html')
        
        user.set_password(new_password)
        db.session.commit()
        write_log(f"Password changed for {user.email}")
        flash('Password changed successfully!', 'success')
        return redirect(url_for('index'))
    
    return render_template('change_password.html')

# ============================================================
# UPLOAD ROUTES
# ============================================================
@app.route('/upload', methods=['POST'])
@limiter.limit("30 per minute")
def upload():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    
    user = User.query.get(session['user_id'])
    ensure_user_dirs(user.id)
    files = request.files.getlist('file')
    
    for file in files:
        if file.filename:
            filename = secure_filename(file.filename)
            if not filename:
                continue
            
            cat = get_category(filename)
            user_dir = get_user_upload_dir(user.id, cat)
            save_path = os.path.join(user_dir, filename)
            
            # Path safety check
            if not is_safe_path(user_dir, save_path):
                write_log(f"Unsafe path blocked: {filename}", 'error')
                continue
            
            # Quota check (0 means unlimited)
            file.seek(0, os.SEEK_END)
            file_size = file.tell()
            file.seek(0)
            user_quota = user.get_quota_mb()
            if user_quota > 0:
                current_usage = get_user_usage_bytes(user.id)
                if current_usage + file_size > user_quota * 1024 * 1024:
                    flash(f'Quota exceeded! ({user.usage_mb():.1f} / {user_quota} MB)', 'error')
                    continue
            
            # Save file
            file.save(save_path)
            
            # Duplicate detection
            file_hash = hash_file(save_path)
            existing = find_duplicate(user.id, file_hash)
            if existing and get_setting('DUPLICATE_POLICY', 'reject') == 'reject':
                os.remove(save_path)
                write_log(f"DUPLICATE REJECTED -> {filename} (same as {existing.filename})")
                flash(f'Duplicate skipped: "{filename}" already exists', 'error')
                continue
            
            # Create thumbnail for images
            thumb_path = None
            if cat == 'images':
                thumb_dir = get_user_thumb_dir(user.id, cat)
                thumb_path = os.path.join(thumb_dir, filename)
                create_thumbnail(save_path, thumb_path)
            
            # Record in DB
            record = FileRecord(
                filename=filename,
                original_name=file.filename,
                category=cat,
                size=file_size,
                user_id=user.id,
                path=save_path,
                file_hash=file_hash
            )
            db.session.add(record)
            db.session.commit()
            
            write_log(f"UPLOAD SUCCESS -> {filename} ({cat}, {file_size/1024/1024:.2f} MB)")
    
    return redirect(url_for('index'))

@app.route('/upload-chunk', methods=['POST'])
@limiter.limit("30 per minute")
def upload_chunk():
    if not session.get('logged_in'):
        return jsonify({'error': 'Unauthorized'}), 401
    
    user = User.query.get(session['user_id'])
    ensure_user_dirs(user.id)
    chunk = request.files.get('chunk')
    if not chunk:
        return jsonify({'error': 'No chunk provided'}), 400
    
    chunk_index = int(request.form.get('chunkIndex', 0))
    total_chunks = int(request.form.get('totalChunks', 1))
    filename = secure_filename(request.form.get('filename', ''))
    file_id = request.form.get('fileId', str(uuid.uuid4()))
    
    if not filename:
        return jsonify({'error': 'Invalid filename'}), 400
    
    temp_dir = os.path.join(TEMP_BASE, file_id)
    os.makedirs(temp_dir, exist_ok=True)
    
    chunk.save(os.path.join(temp_dir, f"chunk_{chunk_index}"))
    
    received = len([f for f in os.listdir(temp_dir) if f.startswith('chunk_')])
    
    if received == total_chunks:
        cat = get_category(filename)
        user_dir = get_user_upload_dir(user.id, cat)
        final_path = os.path.join(user_dir, filename)
        
        if not is_safe_path(user_dir, final_path):
            return jsonify({'error': 'Unsafe path'}), 403
        
        # Quota check before merge (0 means unlimited)
        total_size = sum(os.path.getsize(os.path.join(temp_dir, f"chunk_{i}")) for i in range(total_chunks))
        user_quota = user.get_quota_mb()
        if user_quota > 0:
            current_usage = get_user_usage_bytes(user.id)
            if current_usage + total_size > user_quota * 1024 * 1024:
                shutil.rmtree(temp_dir, ignore_errors=True)
                return jsonify({'error': 'Quota exceeded'}), 413
        
        # Merge chunks (hash while writing)
        hasher = hashlib.sha256()
        with open(final_path, 'wb') as outfile:
            for i in range(total_chunks):
                chunk_path = os.path.join(temp_dir, f"chunk_{i}")
                with open(chunk_path, 'rb') as infile:
                    while True:
                        buf = infile.read(1024 * 1024)
                        if not buf:
                            break
                        outfile.write(buf)
                        hasher.update(buf)
        file_hash = hasher.hexdigest()
        
        shutil.rmtree(temp_dir, ignore_errors=True)
        
        # Duplicate detection
        existing = find_duplicate(user.id, file_hash)
        if existing and get_setting('DUPLICATE_POLICY', 'reject') == 'reject':
            os.remove(final_path)
            write_log(f"DUPLICATE REJECTED -> {filename} (same as {existing.filename})")
            return jsonify({'status': 'duplicate', 'existing': existing.original_name or existing.filename})
        
        # Thumbnail
        if cat == 'images':
            thumb_dir = get_user_thumb_dir(user.id, cat)
            create_thumbnail(final_path, os.path.join(thumb_dir, filename))
        
        # Record in DB
        record = FileRecord(
            filename=filename,
            original_name=filename,
            category=cat,
            size=total_size,
            user_id=user.id,
            path=final_path,
            file_hash=file_hash
        )
        db.session.add(record)
        db.session.commit()
        
        write_log(f"CHUNK UPLOAD COMPLETE -> {filename}")
        return jsonify({'status': 'complete', 'filename': filename})
    
    return jsonify({'status': 'chunk_received', 'progress': received / total_chunks})

# ============================================================
# FILE ROUTES
# ============================================================
@app.route('/download/<int:file_id>')
def download_file(file_id):
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    
    record = FileRecord.query.get_or_404(file_id)
    user = User.query.get(session['user_id'])
    
    # Permission check: own file or admin/partner
    if record.user_id != user.id and not user.can_see_all_files():
        return "Forbidden", 403
    
    if record.is_deleted:
        return "File deleted", 404
    
    if not os.path.exists(record.path):
        return "File not found", 404
    
    return send_from_directory(os.path.dirname(record.path), record.filename)

@app.route('/thumbnail/<int:file_id>')
def thumbnail_file(file_id):
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    
    record = FileRecord.query.get_or_404(file_id)
    user = User.query.get(session['user_id'])
    
    if record.user_id != user.id and not user.can_see_all_files():
        return "Forbidden", 403
    
    if record.is_deleted:
        return "File deleted", 404
    
    thumb_dir = get_user_thumb_dir(record.user_id, record.category)
    thumb_path = os.path.join(thumb_dir, get_thumb_name(record.filename, record.category))
    
    if not os.path.exists(thumb_path) and os.path.exists(record.path):
        create_thumbnail(record.path, thumb_path, record.category)
    
    if os.path.exists(thumb_path):
        return send_from_directory(thumb_dir, record.filename)
    
    # Fallback to original
    if os.path.exists(record.path):
        return send_from_directory(os.path.dirname(record.path), record.filename)
    
    return "File not found", 404

@app.route('/delete/<int:file_id>', methods=['POST'])
def delete_file(file_id):
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    
    record = FileRecord.query.get_or_404(file_id)
    user = User.query.get(session['user_id'])
    
    # Can only delete own files (admin can delete any but let's keep it simple)
    if record.user_id != user.id and not user.is_admin():
        return "Forbidden", 403
    
    record.is_deleted = True
    record.deleted_at = datetime.utcnow()
    db.session.commit()
    
    write_log(f"FILE MOVED TO RECYCLE BIN -> {record.filename}")
    return redirect(request.referrer or url_for('all_files'))

@app.route('/recycle-bin')
def recycle_bin():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    
    user = User.query.get(session['user_id'])
    files = base_visible_query(user, include_deleted=True).order_by(FileRecord.deleted_at.desc()).all()
    return render_template('recycle_bin.html', files=files)

@app.route('/restore/<int:file_id>', methods=['POST'])
def restore_file(file_id):
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    
    record = FileRecord.query.get_or_404(file_id)
    user = User.query.get(session['user_id'])
    
    if record.user_id != user.id and not user.can_see_all_files():
        return "Forbidden", 403
    
    record.is_deleted = False
    record.deleted_at = None
    db.session.commit()
    
    write_log(f"FILE RESTORED -> {record.filename}")
    return redirect(url_for('recycle_bin'))

@app.route('/permanent-delete/<int:file_id>', methods=['POST'])
def permanent_delete(file_id):
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    
    record = FileRecord.query.get_or_404(file_id)
    user = User.query.get(session['user_id'])
    
    if record.user_id != user.id and not user.can_see_all_files():
        return "Forbidden", 403
    
    purge_record(record)
    return redirect(url_for('recycle_bin'))

# ============================================================
# API: FILES (PAGINATED LIST FOR LOAD MORE)
# ============================================================
VIDEO_MIMES = {
    'mp4': 'video/mp4',
    'm4v': 'video/mp4',
    'webm': 'video/webm',
    'mov': 'video/quicktime',
    'mkv': 'video/x-matroska',
    'avi': 'video/x-msvideo',
}

def _serialize_file(record):
    return {
        'id': record.id,
        'name': record.original_name or record.filename,
        'category': record.category,
        'size': record.size,
        'created_at': record.created_at.strftime('%Y-%m-%d %H:%M') if record.created_at else '',
        'owner': record.user.email if record.user else '',
        'url': url_for('download_file', file_id=record.id),
        'thumb_url': url_for('thumbnail_file', file_id=record.id),
        'stream_url': url_for('stream_file', file_id=record.id),
    }

@app.route('/api/files')
def api_files():
    if not session.get('logged_in'):
        return jsonify({'error': 'Unauthorized'}), 401
    
    user = User.query.get(session['user_id'])
    page = max(request.args.get('page', 1, type=int), 1)
    per_page = min(request.args.get('per_page', 50, type=int), 200)
    
    query = base_visible_query(user)
    category = request.args.get('category', '')
    if category in SUB_FOLDERS:
        query = query.filter(FileRecord.category == category)
    q = request.args.get('q', '').strip()
    if q:
        query = query.filter(db.or_(
            FileRecord.filename.ilike(f'%{q}%'),
            FileRecord.original_name.ilike(f'%{q}%')
        ))
    
    total = query.count()
    records = query.order_by(FileRecord.created_at.desc()).offset((page - 1) * per_page).limit(per_page).all()
    
    return jsonify({
        'files': [_serialize_file(r) for r in records],
        'page': page,
        'total': total,
        'has_next': page * per_page < total
    })

# ============================================================
# VIDEO STREAMING (RANGE REQUEST SUPPORT)
# ============================================================
@app.route('/stream/<int:file_id>')
def stream_file(file_id):
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    
    record = FileRecord.query.get_or_404(file_id)
    user = User.query.get(session['user_id'])
    
    if record.user_id != user.id and not user.can_see_all_files():
        return "Forbidden", 403
    
    if record.is_deleted:
        return "File deleted", 404
    
    if not os.path.exists(record.path):
        return "File not found", 404
    
    ext = os.path.splitext(record.filename)[1].lower().lstrip('.')
    mimetype = VIDEO_MIMES.get(ext) or mimetypes.guess_type(record.filename)[0] or 'application/octet-stream'
    
    return send_from_directory(
        os.path.dirname(record.path), record.filename,
        conditional=True, mimetype=mimetype
    )

# ============================================================
# BATCH OPERATIONS
# ============================================================
def _parse_batch_ids():
    data = request.get_json(silent=True) or {}
    ids = data.get('ids')
    if not isinstance(ids, list) or not ids:
        return None
    try:
        clean_ids = [int(i) for i in ids][:1000]
    except (TypeError, ValueError):
        return None
    return clean_ids

def _batch_process(ids, mode):
    """mode: 'delete' | 'restore' | 'purge'. Returns (processed, failed:list)."""
    user = User.query.get(session['user_id'])
    processed = 0
    failed = []
    
    for fid in ids:
        record = FileRecord.query.get(fid)
        if not record:
            failed.append({'id': fid, 'reason': 'not found'})
            continue
        
        if mode == 'delete':
            allowed = record.user_id == user.id or user.is_admin()
            if not allowed:
                failed.append({'id': fid, 'reason': 'forbidden'})
                continue
            if record.is_deleted:
                processed += 1
                continue
            record.is_deleted = True
            record.deleted_at = datetime.utcnow()
            db.session.commit()
            write_log(f"FILE MOVED TO RECYCLE BIN -> {record.filename}")
            processed += 1
        
        elif mode == 'restore':
            allowed = record.user_id == user.id or user.can_see_all_files()
            if not allowed:
                failed.append({'id': fid, 'reason': 'forbidden'})
                continue
            if not record.is_deleted:
                processed += 1
                continue
            record.is_deleted = False
            record.deleted_at = None
            db.session.commit()
            write_log(f"FILE RESTORED -> {record.filename}")
            processed += 1
        
        elif mode == 'purge':
            allowed = record.user_id == user.id or user.can_see_all_files()
            if not allowed:
                failed.append({'id': fid, 'reason': 'forbidden'})
                continue
            if purge_record(record):
                processed += 1
            else:
                failed.append({'id': fid, 'reason': 'delete failed'})
    
    return processed, failed

@app.route('/files/batch-delete', methods=['POST'])
def batch_delete():
    if not session.get('logged_in'):
        return jsonify({'error': 'Unauthorized'}), 401
    ids = _parse_batch_ids()
    if ids is None:
        return jsonify({'error': 'Invalid ids'}), 400
    processed, failed = _batch_process(ids, 'delete')
    return jsonify({'ok': True, 'processed': processed, 'failed': failed})

@app.route('/files/batch-restore', methods=['POST'])
def batch_restore():
    if not session.get('logged_in'):
        return jsonify({'error': 'Unauthorized'}), 401
    ids = _parse_batch_ids()
    if ids is None:
        return jsonify({'error': 'Invalid ids'}), 400
    processed, failed = _batch_process(ids, 'restore')
    return jsonify({'ok': True, 'processed': processed, 'failed': failed})

@app.route('/files/batch-permanent-delete', methods=['POST'])
def batch_permanent_delete():
    if not session.get('logged_in'):
        return jsonify({'error': 'Unauthorized'}), 401
    ids = _parse_batch_ids()
    if ids is None:
        return jsonify({'error': 'Invalid ids'}), 400
    processed, failed = _batch_process(ids, 'purge')
    return jsonify({'ok': True, 'processed': processed, 'failed': failed})

# ============================================================
# BATCH ZIP DOWNLOAD
# ============================================================
@app.route('/download-zip')
def download_zip():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    
    raw = request.args.get('ids', '')
    try:
        ids = [int(x) for x in raw.split(',') if x.strip()][:1000]
    except ValueError:
        return "Invalid ids", 400
    if not ids:
        return "No files selected", 400
    
    user = User.query.get(session['user_id'])
    records = []
    total_size = 0
    for fid in ids:
        record = FileRecord.query.get(fid)
        if not record or record.is_deleted:
            continue
        if record.user_id != user.id and not user.can_see_all_files():
            write_log(f"ZIP skipped forbidden file id={fid} for {user.email}", 'error')
            continue
        if not os.path.exists(record.path):
            continue
        records.append(record)
        total_size += record.size or 0
    
    if not records:
        return "No downloadable files", 404
    
    max_bytes = int(get_setting('ZIP_MAX_TOTAL_MB', 4096)) * 1024 * 1024
    if total_size > max_bytes:
        return f"Total size {total_size / (1024**3):.2f} GB exceeds limit", 413
    
    free = shutil.disk_usage(TEMP_BASE).free
    if total_size > free - (200 * 1024 * 1024):
        return "Not enough disk space", 507
    
    zip_dir = os.path.join(TEMP_BASE, 'zips')
    os.makedirs(zip_dir, exist_ok=True)
    zip_path = os.path.join(zip_dir, f"{uuid.uuid4().hex}.zip")
    
    used_names = set()
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_STORED) as zf:
        for record in records:
            arcname = record.original_name or record.filename
            base_name, ext = os.path.splitext(arcname)
            n = 1
            while arcname.lower() in used_names:
                arcname = f"{base_name}_{n}{ext}"
                n += 1
            used_names.add(arcname.lower())
            zf.write(record.path, arcname)
    
    write_log(f"ZIP DOWNLOAD -> {len(records)} files ({total_size / (1024*1024):.2f} MB)")
    download_name = f"windy-private-cloud-{datetime.now().strftime('%Y%m%d-%H%M%S')}.zip"
    return send_file(zip_path, as_attachment=True, download_name=download_name)

# ============================================================
# SHARE LINKS
# ============================================================
def _get_valid_share(token):
    """Return (share, record) if token is valid, else (None, None)."""
    share = FileShare.query.filter_by(token=token).first()
    if not share or share.revoked:
        return None, None
    if share.expires_at and share.expires_at < datetime.utcnow():
        return None, None
    record = FileRecord.query.get(share.file_id)
    if not record or record.is_deleted:
        return None, None
    if not os.path.exists(record.path):
        return None, None
    return share, record

@app.route('/share/create', methods=['POST'])
def share_create():
    if not session.get('logged_in'):
        return jsonify({'error': 'Unauthorized'}), 401
    
    data = request.get_json(silent=True) or {}
    try:
        file_id = int(data.get('file_id'))
        days = int(data.get('days', 7))
    except (TypeError, ValueError):
        return jsonify({'error': 'Invalid payload'}), 400
    
    user = User.query.get(session['user_id'])
    record = FileRecord.query.get(file_id)
    if not record or record.is_deleted:
        return jsonify({'error': 'File not found'}), 404
    if record.user_id != user.id and not user.can_see_all_files():
        return jsonify({'error': 'Forbidden'}), 403
    
    days = min(max(days, 1), 365)
    share = FileShare(
        file_id=record.id,
        owner_id=user.id,
        token=secrets.token_urlsafe(16),
        expires_at=datetime.utcnow() + timedelta(days=days)
    )
    db.session.add(share)
    db.session.commit()
    
    write_log(f"SHARE CREATED -> {record.filename} ({days} days)")
    return jsonify({
        'ok': True,
        'url': url_for('share_view', token=share.token, _external=True),
        'expires_at': share.expires_at.strftime('%Y-%m-%d %H:%M')
    })

@app.route('/share/revoke', methods=['POST'])
def share_revoke():
    if not session.get('logged_in'):
        return jsonify({'error': 'Unauthorized'}), 401
    
    data = request.get_json(silent=True) or {}
    try:
        share_id = int(data.get('share_id'))
    except (TypeError, ValueError):
        return jsonify({'error': 'Invalid payload'}), 400
    
    user = User.query.get(session['user_id'])
    share = FileShare.query.get(share_id)
    if not share:
        return jsonify({'error': 'Not found'}), 404
    if share.owner_id != user.id and not user.is_admin():
        return jsonify({'error': 'Forbidden'}), 403
    
    share.revoked = True
    db.session.commit()
    write_log(f"SHARE REVOKED -> id={share.id}")
    return jsonify({'ok': True})

@app.route('/s/<token>')
@limiter.limit("30 per minute")
def share_view(token):
    share, record = _get_valid_share(token)
    if not share:
        return render_template('share.html',
                               error='This link is invalid, expired, or has been revoked.'), 410
    
    owner = User.query.get(share.owner_id)
    return render_template('share.html',
                           name=record.original_name or record.filename,
                           size=record.size or 0,
                           category=record.category,
                           owner_email=owner.email if owner else 'Unknown',
                           expires_at=share.expires_at,
                           download_count=share.download_count)

@app.route('/s/<token>/download')
@limiter.limit("30 per minute")
def share_download(token):
    share, record = _get_valid_share(token)
    if not share:
        return "This link is invalid, expired, or has been revoked.", 410
    
    share.download_count += 1
    db.session.commit()
    write_log(f"SHARED FILE DOWNLOADED -> {record.filename}")
    return send_from_directory(os.path.dirname(record.path), record.filename, as_attachment=True)

# ============================================================
# MAINTENANCE: AUTO CLEANUP SCHEDULER
# ============================================================
CLEANUP_MARKER = os.path.join('instance', '.last_cleanup')

def cleanup_once():
    """Run one maintenance pass: purge expired recycle bin, old temp chunks, old zips."""
    stats = {'recycle_purged': 0, 'temp_dirs_removed': 0, 'zips_removed': 0}
    
    try:
        cutoff = datetime.utcnow() - timedelta(days=int(get_setting('RECYCLE_RETENTION_DAYS', 30)))
        expired = FileRecord.query.filter(
            FileRecord.is_deleted == True,
            FileRecord.deleted_at < cutoff
        ).all()
        for record in expired:
            if purge_record(record):
                stats['recycle_purged'] += 1
    except Exception as e:
        write_log(f"Cleanup recycle pass failed: {e}", 'error')
    
    try:
        temp_age_sec = int(get_setting('TEMP_CHUNK_MAX_AGE_HOURS', 24)) * 3600
        now = time.time()
        if os.path.isdir(TEMP_BASE):
            for name in os.listdir(TEMP_BASE):
                full = os.path.join(TEMP_BASE, name)
                if name == 'zips' or not os.path.isdir(full):
                    continue
                if now - os.path.getmtime(full) > temp_age_sec:
                    shutil.rmtree(full, ignore_errors=True)
                    stats['temp_dirs_removed'] += 1
    except Exception as e:
        write_log(f"Cleanup temp pass failed: {e}", 'error')
    
    try:
        zip_dir = os.path.join(TEMP_BASE, 'zips')
        if os.path.isdir(zip_dir):
            now = time.time()
            for name in os.listdir(zip_dir):
                full = os.path.join(zip_dir, name)
                if os.path.isfile(full) and now - os.path.getmtime(full) > 3600:
                    os.remove(full)
                    stats['zips_removed'] += 1
    except Exception as e:
        write_log(f"Cleanup zips pass failed: {e}", 'error')
    
    return stats

def _cleanup_loop():
    while True:
        interval_sec = max(int(get_setting('CLEANUP_INTERVAL_MINUTES', 60)) * 60, 60)
        time.sleep(interval_sec)
        try:
            os.makedirs(os.path.dirname(CLEANUP_MARKER), exist_ok=True)
            if os.path.exists(CLEANUP_MARKER):
                if time.time() - os.path.getmtime(CLEANUP_MARKER) < interval_sec:
                    continue
            with open(CLEANUP_MARKER, 'w') as f:
                f.write(datetime.now().isoformat())
            with app.app_context():
                stats = cleanup_once()
                write_log(f"AUTO CLEANUP -> recycle={stats['recycle_purged']} "
                          f"temp={stats['temp_dirs_removed']} zips={stats['zips_removed']}")
        except Exception as e:
            print(f"[CLEANUP] scheduler error: {e}")

def start_cleanup_scheduler():
    threading.Thread(target=_cleanup_loop, daemon=True).start()

# ============================================================
# MAINTENANCE: MANUAL CLEANUP TRIGGER
# ============================================================
@app.route('/admin/cleanup/run', methods=['POST'])
def admin_cleanup_run():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    user = User.query.get(session['user_id'])
    if not user.is_admin():
        return "Forbidden - Admin only", 403
    
    stats = cleanup_once()
    flash(f"Cleanup done: {stats['recycle_purged']} recycle purged, "
          f"{stats['temp_dirs_removed']} temp dirs removed, "
          f"{stats['zips_removed']} old zips removed", 'success')
    return redirect(url_for('admin_users'))

# ============================================================
# QR CODE
# ============================================================
@app.route('/connect-qr')
def connect_qr():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    
    url, _ = generate_qr()
    return render_template('qr.html', url=url, ip=get_lan_ip())

# ============================================================
# CLIPBOARD SYNC
# ============================================================
@app.route('/clipboard', methods=['POST'])
def set_clipboard():
    if not session.get('logged_in'):
        return jsonify({'error': 'Unauthorized'}), 401
    
    data = request.get_json(force=True)
    content = data.get('content', '')
    email = session.get('username', 'unknown')
    
    entry = ClipboardEntry.query.filter_by(user_email=email).first()
    if entry:
        entry.content = content
        entry.updated_at = datetime.utcnow()
    else:
        entry = ClipboardEntry(user_email=email, content=content, updated_at=datetime.utcnow())
        db.session.add(entry)
    db.session.commit()
    
    write_log(f"CLIPBOARD SET by {email}")
    return jsonify({'status': 'ok'})

@app.route('/clipboard', methods=['GET'])
def get_clipboard():
    if not session.get('logged_in'):
        return jsonify({'error': 'Unauthorized'}), 401
    
    email = session.get('username', 'unknown')
    entry = ClipboardEntry.query.filter_by(user_email=email).first()
    if entry:
        ts = entry.updated_at.isoformat() if entry.updated_at else None
        return jsonify({'content': entry.content or '', 'timestamp': ts})
    return jsonify({'content': '', 'timestamp': None})

# ============================================================
# TEXT SHARE (QUICK NOTES)
# ============================================================
@app.route('/text-share', methods=['GET', 'POST'])
def text_share():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        text = request.form.get('text', '')
        if text.strip():
            user = User.query.get(session['user_id'])
            ensure_user_dirs(user.id)
            user_dir = get_user_upload_dir(user.id, 'others')
            filename = f"note_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
            save_path = os.path.join(user_dir, filename)
            with open(save_path, 'w', encoding='utf-8') as f:
                f.write(text)
            
            size = os.path.getsize(save_path)
            record = FileRecord(
                filename=filename, original_name=filename,
                category='others', size=size,
                user_id=user.id, path=save_path
            )
            db.session.add(record)
            db.session.commit()
            
            write_log(f"TEXT SHARED -> {filename}")
            flash('Text saved successfully!', 'success')
        return redirect(url_for('index'))
    
    return render_template('text_share.html')

# ============================================================
# ADMIN ROUTES
# ============================================================
@app.route('/admin/users')
def admin_users():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    
    user = User.query.get(session['user_id'])
    if not user.is_admin():
        return "Forbidden - Admin only", 403
    
    users = User.query.order_by(User.created_at.desc()).all()
    return render_template('admin_users.html', users=users)

@app.route('/admin/user/<int:user_id>', methods=['GET', 'POST'])
def admin_edit_user(user_id):
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    
    admin = User.query.get(session['user_id'])
    if not admin.is_admin():
        return "Forbidden - Admin only", 403
    
    target = User.query.get_or_404(user_id)
    
    if request.method == 'POST':
        action = request.form.get('action', 'update')
        
        if action == 'delete':
            # Delete user's files first
            for f in target.files:
                if os.path.exists(f.path):
                    os.remove(f.path)
                thumb_dir = get_user_thumb_dir(f.user_id, f.category)
                thumb = os.path.join(thumb_dir, f.filename)
                if os.path.exists(thumb):
                    os.remove(thumb)
                db.session.delete(f)
            db.session.delete(target)
            db.session.commit()
            write_log(f"ADMIN DELETED USER -> {target.email}")
            flash(f'User {target.email} deleted', 'success')
            return redirect(url_for('admin_users'))
        
        # Update user
        target.email = request.form.get('email', target.email).strip().lower()
        new_tier = request.form.get('tier', target.tier)
        if new_tier in ('admin', 'partner', 'family', 'general'):
            target.tier = new_tier
        
        # Reset password if provided
        new_password = request.form.get('new_password', '').strip()
        if new_password:
            pw_error = validate_password(new_password)
            if pw_error:
                flash(pw_error, 'error')
                return render_template('admin_edit_user.html', user=target)
            target.set_password(new_password)
        
        # Reset backup password if provided
        new_backup = request.form.get('new_backup', '').strip()
        if new_backup and new_backup.isdigit() and len(new_backup) >= 9:
            target.set_backup_password(new_backup)
        
        db.session.commit()
        write_log(f"ADMIN UPDATED USER -> {target.email}")
        flash('User updated successfully', 'success')
        return redirect(url_for('admin_users'))
    
    return render_template('admin_edit_user.html', user=target)

def _require_admin():
    if not session.get('logged_in'):
        return None
    user = User.query.get(session['user_id'])
    return user if user and user.is_admin() else None

@app.route('/admin/logs')
def admin_logs():
    admin = _require_admin()
    if admin is None:
        return "Forbidden - Admin only", 403
    
    level = request.args.get('level', 'all')
    try:
        lines_wanted = min(max(int(request.args.get('lines', 500)), 50), 5000)
    except ValueError:
        lines_wanted = 500
    
    entries = read_log_tail(lines_wanted)
    if level in ('info', 'error'):
        entries = [e for e in entries if e['level'] == level]
    
    error_count = sum(1 for e in read_log_tail(5000) if e['level'] == 'error')
    return render_template('admin_logs.html', entries=entries, level=level,
                           lines=lines_wanted, error_count=error_count)

@app.route('/admin/stats')
def admin_stats():
    admin = _require_admin()
    if admin is None:
        return "Forbidden - Admin only", 403
    
    users = User.query.order_by(User.created_at.desc()).all()
    user_stats = []
    for u in users:
        usage_bytes = get_user_usage_bytes(u.id)
        quota_mb = u.get_quota_mb()
        file_count = FileRecord.query.filter_by(user_id=u.id, is_deleted=False).count()
        user_stats.append({
            'email': u.email,
            'tier': u.tier,
            'files': file_count,
            'usage_mb': round(usage_bytes / (1024 * 1024), 1),
            'quota_mb': quota_mb,
            'percent': round((usage_bytes / (quota_mb * 1024 * 1024)) * 100, 1) if quota_mb else 0
        })
    
    cat_rows = db.session.query(
        FileRecord.category,
        db.func.count(FileRecord.id),
        db.func.sum(FileRecord.size)
    ).filter(FileRecord.is_deleted == False).group_by(FileRecord.category).all()
    category_stats = [{'category': c or 'others', 'count': n,
                       'size_mb': round((s or 0) / (1024 * 1024), 1)} for c, n, s in cat_rows]
    
    total_size_bytes = db.session.query(db.func.sum(FileRecord.size)).filter(
        FileRecord.is_deleted == False).scalar() or 0
    recycle_count = FileRecord.query.filter(FileRecord.is_deleted == True).count()
    
    max_usage_mb = max([us['usage_mb'] for us in user_stats], default=0) or 1
    
    return render_template('admin_stats.html',
                           user_stats=user_stats,
                           category_stats=category_stats,
                           total_size_gb=round(total_size_bytes / (1024 ** 3), 2),
                           total_files=sum(cs['count'] for cs in category_stats),
                           recycle_count=recycle_count,
                           max_usage_mb=max_usage_mb)

@app.route('/admin')
def admin_console():
    admin = _require_admin()
    if admin is None:
        return "Forbidden - Admin only", 403
    
    total_users = User.query.count()
    total_files = FileRecord.query.filter(FileRecord.is_deleted == False).count()
    total_bytes = db.session.query(db.func.sum(FileRecord.size)).filter(
        FileRecord.is_deleted == False).scalar() or 0
    recycle_count = FileRecord.query.filter(FileRecord.is_deleted == True).count()
    active_shares = FileShare.query.filter(FileShare.revoked == False).count()
    
    return render_template('admin_console.html',
                           total_users=total_users,
                           total_files=total_files,
                           total_size_gb=round(total_bytes / (1024 ** 3), 2),
                           recycle_count=recycle_count,
                           active_shares=active_shares,
                           recycle_days=get_setting('RECYCLE_RETENTION_DAYS', 30),
                           cleanup_interval=get_setting('CLEANUP_INTERVAL_MINUTES', 60),
                           password_min=get_setting('PASSWORD_MIN_LENGTH', 8),
                           dup_policy=get_setting('DUPLICATE_POLICY', 'reject'),
                           idle_minutes=get_setting('SESSION_IDLE_MINUTES', 120),
                           zip_max_mb=int(get_setting('ZIP_MAX_TOTAL_MB', 4096)))

@app.route('/admin/settings', methods=['GET', 'POST'])
def admin_settings():
    admin = _require_admin()
    if admin is None:
        return "Forbidden - Admin only", 403
    
    if request.method == 'POST':
        saved, errors = 0, []
        for spec in EDITABLE_SETTINGS:
            raw = request.form.get(spec['key'])
            if raw is None:
                continue
            raw = str(raw).strip()
            try:
                if spec['type'] == 'int':
                    val = int(raw)
                    if val < spec.get('min', -(10**9)) or val > spec.get('max', 10**9):
                        raise ValueError
                elif spec['type'] == 'select':
                    if raw not in spec['options']:
                        raise ValueError
                    val = raw
                else:
                    val = raw
            except ValueError:
                errors.append(f"{spec['label']}: invalid value '{raw}'")
                continue
            set_setting(spec['key'], val)
            saved += 1
        
        write_log(f"SETTINGS UPDATED ({saved} changed)")
        if saved:
            flash(f'Saved {saved} setting(s) — effective immediately', 'success')
        for err in errors:
            flash(err, 'error')
        return redirect(url_for('admin_settings'))
    
    current = {}
    for spec in EDITABLE_SETTINGS:
        dflt = app.config.get(spec['key'])
        if spec['key'] == 'ZIP_MAX_TOTAL_MB':
            dflt = app.config.get('ZIP_MAX_TOTAL_BYTES', 4 * 1024 * 1024 * 1024) // (1024 * 1024)
        current[spec['key']] = get_setting(spec['key'], dflt)
    return render_template('admin_settings.html', specs=EDITABLE_SETTINGS, current=current)

# ============================================================
# MAIN ROUTES (with visibility)
# ============================================================
@app.route('/')
def index():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    
    user = User.query.get(session['user_id'])
    recent = base_visible_query(user).order_by(FileRecord.created_at.desc()).limit(10).all()
    return render_template('index.html', files=recent, user_tier=user.tier)

@app.route('/gallery')
def gallery():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    
    user = User.query.get(session['user_id'])
    page = request.args.get('page', 1, type=int)
    per_page = min(request.args.get('per_page', 60, type=int), 200)
    query = base_visible_query(user).filter(FileRecord.category.in_(['images', 'videos']))
    total = query.count()
    media = query.order_by(FileRecord.created_at.desc()).offset((page - 1) * per_page).limit(per_page).all()
    has_next = page * per_page < total
    return render_template('gallery.html', media=media, user_tier=user.tier, page=page, has_next=has_next)

@app.route('/all-files')
def all_files():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    
    user = User.query.get(session['user_id'])
    page = request.args.get('page', 1, type=int)
    per_page = min(request.args.get('per_page', 50, type=int), 200)
    query = base_visible_query(user)
    total = query.count()
    files = query.order_by(FileRecord.created_at.desc()).offset((page - 1) * per_page).limit(per_page).all()
    has_next = page * per_page < total
    return render_template('all_files.html', files=files, user_tier=user.tier, page=page, has_next=has_next)

@app.route('/search')
def search():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    
    query_str = request.args.get('q', '').strip()
    if not query_str:
        return render_template('search.html', files=[], query='', user_tier=User.query.get(session['user_id']).tier)
    
    user = User.query.get(session['user_id'])
    page = request.args.get('page', 1, type=int)
    per_page = min(request.args.get('per_page', 50, type=int), 200)
    
    base = base_visible_query(user).filter(
        db.or_(
            FileRecord.filename.ilike(f'%{query_str}%'),
            FileRecord.original_name.ilike(f'%{query_str}%')
        )
    )
    total = base.count()
    files = base.order_by(FileRecord.created_at.desc()).offset((page - 1) * per_page).limit(per_page).all()
    has_next = page * per_page < total
    
    return render_template('search.html', files=files, query=query_str, user_tier=user.tier,
                           page=page, has_next=has_next)

# ============================================================
# API: HEALTH (public, for monitoring)
# ============================================================
@app.route('/health')
def health():
    db_ok = False
    try:
        db.session.execute(db.text('SELECT 1'))
        db_ok = True
    except Exception:
        pass
    try:
        disk_free_gb = round(shutil.disk_usage(UPLOAD_BASE).free / (1024 ** 3), 2)
    except Exception:
        disk_free_gb = None
    return jsonify({
        'status': 'ok' if db_ok else 'degraded',
        'database': db_ok,
        'disk_free_gb': disk_free_gb,
        'https': USE_HTTPS,
        'time': datetime.utcnow().isoformat() + 'Z'
    })

# ============================================================
# API: STATS
# ============================================================
@app.route('/api/stats')
def api_stats():
    if not session.get('logged_in'):
        return jsonify({'error': 'Unauthorized'}), 401
    
    user = User.query.get(session['user_id'])
    if user.can_see_all_files():
        total_files = FileRecord.query.filter_by(is_deleted=False).count()
    else:
        total_files = FileRecord.query.filter_by(user_id=user.id, is_deleted=False).count()
    
    usage = user.usage_mb()
    quota = user.get_quota_mb()
    
    return jsonify({
        'total_files': total_files,
        'usage_mb': usage,
        'quota_mb': quota,
        'percent': round((usage / quota) * 100, 1) if quota > 0 else 0,
        'tier': user.tier
    })

# ============================================================
# SETTINGS
# ============================================================
@app.route('/toggle-dark-mode', methods=['POST'])
def toggle_dark_mode():
    session['dark_mode'] = not session.get('dark_mode', False)
    return jsonify({'dark_mode': session['dark_mode']})

# ============================================================
# ERROR HANDLERS
# ============================================================
@app.errorhandler(404)
def not_found(e):
    return render_template('login.html'), 404

@app.errorhandler(413)
def too_large(e):
    flash('File too large!', 'error')
    return redirect(url_for('index'))

# ============================================================
# MAIN
# ============================================================
def get_ssl_context():
    if not USE_HTTPS:
        return None
    cert = app.config.get('SSL_CERT_PATH', 'ssl/cert.pem')
    key = app.config.get('SSL_KEY_PATH', 'ssl/key.pem')
    if os.path.exists(cert) and os.path.exists(key):
        return (cert, key)
    print("[SSL] Certificate files not found. Using adhoc (self-signed).")
    return 'adhoc'

with app.app_context():
    for u in User.query.all():
        ensure_user_dirs(u.id)

start_cleanup_scheduler()

if __name__ == '__main__':
    ssl_context = get_ssl_context()
    if ssl_context:
        print("[SSL] Running with HTTPS enabled")
    app.run(host='0.0.0.0', port=5000, debug=False, ssl_context=ssl_context)
