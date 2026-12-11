"""Celery setup and the beat schedule (daily reminders and the monthly report)."""

from celery import Celery
from celery.schedules import crontab
from config import Config

celery = Celery("emp", broker=Config.CELERY_BROKER_URL, backend=Config.CELERY_RESULT_BACKEND)
celery.conf.update(
    timezone="Asia/Kolkata",
    enable_utc=False,
    broker_connection_retry_on_startup=True,
    broker_connection_timeout=2,
    broker_transport_options={"max_retries": 1},
    task_publish_retry_policy={"max_retries": 1, "interval_start": 0, "interval_max": 0.2},
    beat_schedule={
        # a. Daily reminder to students
        "daily-exam-reminders": {
            "task": "tasks.daily_exam_reminders",
            "schedule": crontab(hour=Config.REMINDER_HOUR, minute=Config.REMINDER_MINUTE),
        },
        # b. Monthly report on 1st of every month
        "monthly-exam-report": {
            "task": "tasks.monthly_report",
            "schedule": crontab(day_of_month=1, hour=6, minute=0),
        },
    },
)
