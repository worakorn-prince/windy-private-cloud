import os
import secrets
from datetime import timedelta

class Config:
    SECRET_KEY = os.environ.get('WINDY_SECRET_KEY') or secrets.token_hex(32)
    UPLOAD_FOLDER = 'uploads'
    THUMBNAIL_FOLDER = 'thumbnails'
    TEMP_FOLDER = 'uploads/temp'
    # No MAX_CONTENT_LENGTH - unlimited file size, only limited by user quota
    ALLOWED_EXTENSIONS = {
        'images': ['png', 'jpg', 'jpeg', 'gif', 'webp', 'bmp', 'svg', 'heic', 'heif'],
        'videos': ['mp4', 'mov', 'avi', 'mkv', 'webm', 'flv', 'wmv'],
        'audio': ['mp3', 'm4a', 'wav', 'flac', 'ogg', 'aac'],
        'others': []
    }
    SUB_FOLDERS = ['images', 'videos', 'audio', 'others']
    THUMB_SIZE = (300, 300)
    RATELIMIT_STORAGE_URL = os.environ.get('RATELIMIT_STORAGE_URL', 'memory://')
    SQLALCHEMY_DATABASE_URI = 'sqlite:///cloud.db'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SSL_CERT_PATH = os.environ.get('SSL_CERT_PATH', 'ssl/cert.pem')
    SSL_KEY_PATH = os.environ.get('SSL_KEY_PATH', 'ssl/key.pem')

    # Maintenance
    RECYCLE_RETENTION_DAYS = int(os.environ.get('RECYCLE_RETENTION_DAYS', 30))
    TEMP_CHUNK_MAX_AGE_HOURS = int(os.environ.get('TEMP_CHUNK_MAX_AGE_HOURS', 24))
    CLEANUP_INTERVAL_MINUTES = int(os.environ.get('CLEANUP_INTERVAL_MINUTES', 60))
    ZIP_MAX_TOTAL_BYTES = int(os.environ.get('ZIP_MAX_TOTAL_BYTES', 4 * 1024 * 1024 * 1024))

    # Security
    PASSWORD_MIN_LENGTH = int(os.environ.get('PASSWORD_MIN_LENGTH', 8))
    SESSION_IDLE_MINUTES = int(os.environ.get('SESSION_IDLE_MINUTES', 120))
    REMEMBER_ME_DAYS = 30
    PERMANENT_SESSION_LIFETIME = timedelta(days=REMEMBER_ME_DAYS)

    # Upload behaviour
    DUPLICATE_POLICY = os.environ.get('DUPLICATE_POLICY', 'reject')
