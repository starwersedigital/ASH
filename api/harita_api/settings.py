"""
Harita API ayarları. Django yalnızca API'dir (GELISTIRME.md 1): HTML sayfa üretmez, sitenin herkese açık
içeriği Astro'dadır. Aynı alan adında /api/ altında çalışır; oturum çerezi ve CSRF doğrudan işler.

Bütün gizli ve ortama bağlı değerler ortam değişkeninden gelir (sunucuda deploy/.env, yerelde boş:
SQLite + DEBUG + e-postalar konsola yazılır).
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def ortam(ad: str, varsayilan: str = "") -> str:
    return os.environ.get(ad, varsayilan)


def ortam_listesi(ad: str, varsayilan: str = "") -> list[str]:
    return [x.strip() for x in ortam(ad, varsayilan).split(",") if x.strip()]


DEBUG = ortam("DJANGO_DEBUG", "1") == "1"
SECRET_KEY = ortam("DJANGO_SECRET_KEY", "yerel-gelistirme-anahtari-yayinda-kullanilmaz" if DEBUG else "")
if not SECRET_KEY:
    raise RuntimeError("DJANGO_SECRET_KEY tanımlı değil.")

ALLOWED_HOSTS = ortam_listesi("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = ortam_listesi("DJANGO_CSRF_TRUSTED_ORIGINS", "http://localhost:4321")

# Sitenin adresi: giriş bağlantısı e-postada bu adresle kurulur
SITE_URL = ortam("SITE_URL", "http://localhost:4321").rstrip("/")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "takip",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "takip.middleware.EkipIpucuMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "harita_api.urls"
WSGI_APPLICATION = "harita_api.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        # Yönetim paneli görünümü (logo, başlık): templates/admin/base_site.html
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

# Veritabanı: POSTGRES_DB tanımlıysa PostgreSQL (sunucu, Docker), değilse yerel SQLite
if ortam("POSTGRES_DB"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": ortam("POSTGRES_DB"),
            "USER": ortam("POSTGRES_USER"),
            "PASSWORD": ortam("POSTGRES_PASSWORD"),
            "HOST": ortam("POSTGRES_HOST", "db"),
            "PORT": ortam("POSTGRES_PORT", "5432"),
            "CONN_MAX_AGE": 60,
        }
    }
else:
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
]

LANGUAGE_CODE = "tr"
TIME_ZONE = "Europe/Istanbul"
USE_I18N = True
USE_TZ = True

# Yönetim paneli (/api/admin/) statik dosyaları; WhiteNoise sunar, nginx'e ayrıca ayar gerekmez
STATIC_URL = "/api/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

# Oturum: ekip üyesi 30 gün açık kalır. Çerezler yalnızca HTTPS'te (yayında).
# Oturum her istekte yenilenir: siteyi kullanan ekip üyesinden giriş istenmez; 90 gün hiç girilmezse düşer
SESSION_COOKIE_AGE = 60 * 60 * 24 * 90
SESSION_SAVE_EVERY_REQUEST = True
SESSION_EXPIRE_AT_BROWSER_CLOSE = False
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SAMESITE = "Lax"
# nginx HTTPS'i sonlandırıp vekil olarak iletir
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
USE_X_FORWARDED_HOST = True

# E-posta: giriş bağlantıları. Yerelde konsola yazılır; yayında SMTP (Google Workspace)
if ortam("EMAIL_HOST"):
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    EMAIL_HOST = ortam("EMAIL_HOST")
    EMAIL_PORT = int(ortam("EMAIL_PORT", "587"))
    EMAIL_HOST_USER = ortam("EMAIL_HOST_USER")
    EMAIL_HOST_PASSWORD = ortam("EMAIL_HOST_PASSWORD")
    EMAIL_USE_TLS = ortam("EMAIL_USE_TLS", "1") == "1"
    EMAIL_TIMEOUT = 20
else:
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
DEFAULT_FROM_EMAIL = ortam("DEFAULT_FROM_EMAIL", "Sürdürülebilirlik Ekosistemi Haritası <info@netzerotekmer.com.tr>")

# Önbellek: giriş isteği sınırı gibi sayaçlar. Yayında gunicorn işçileri arasında ortak olsun diye dosyada.
if not DEBUG:
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.filebased.FileBasedCache", "LOCATION": "/tmp/harita-onbellek"}}

# Giriş bağlantısının geçerlilik süresi (saniye)
GIRIS_BAGLANTISI_SURESI = 30 * 60

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"konsol": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["konsol"], "level": "INFO"},
}
