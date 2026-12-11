"""Settings (database, Redis, Celery, email). Each value can be overridden with an environment variable."""

import os

BASE = os.path.abspath(os.path.dirname(__file__))


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "change-me-in-production")
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL", "sqlite:///" + os.path.join(BASE, "instance", "emp.db")
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    TOKEN_MAX_AGE = 60 * 60 * 24  # seconds

    # Redis: cache (db 0), celery broker (db 1), celery results (db 2)
    REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    CELERY_BROKER_URL = os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/1")
    CELERY_RESULT_BACKEND = os.getenv("CELERY_RESULT_BACKEND", "redis://localhost:6379/2")
    CACHE_TTL = int(os.getenv("CACHE_TTL", "120"))  # seconds

    # Seeded (single) admin
    ADMIN_NAME = "Administrator"
    ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@emp.local")
    ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "Admin@123")

    # Mail (default: MailHog / any local SMTP debug server on :1025).
    # If SMTP is unreachable, emails are written to ./outbox/*.html instead.
    SMTP_HOST = os.getenv("SMTP_HOST", "localhost")
    SMTP_PORT = int(os.getenv("SMTP_PORT", "1025"))
    SMTP_USER = os.getenv("SMTP_USER", "")
    SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
    SMTP_STARTTLS = os.getenv("SMTP_STARTTLS", "0") == "1"
    MAIL_FROM = os.getenv("MAIL_FROM", "emp@emp.local")
    GCHAT_WEBHOOK_URL = os.getenv("GCHAT_WEBHOOK_URL", "")

    EXPORT_DIR = os.path.join(BASE, "exports")
    REPORT_DIR = os.path.join(BASE, "reports")
    OUTBOX_DIR = os.path.join(BASE, "outbox")

    # Celery beat schedule
    REMINDER_HOUR = int(os.getenv("REMINDER_HOUR", "8"))
    REMINDER_MINUTE = int(os.getenv("REMINDER_MINUTE", "0"))
