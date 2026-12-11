"""Celery jobs. Run:  celery -A tasks.celery worker -l info   and   celery -A tasks.celery beat -l info"""

import csv
import os
import sys
import uuid

# The worker is started with the `celery` command, which only adds this folder to sys.path
# while loading tasks.py. Add it permanently so the lazy imports below (app, models...) work.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from datetime import date, datetime, timedelta
from celery_app import celery

_app = None


def flask_app():
    global _app
    if _app is None:
        from app import create_app

        _app = create_app()
    return _app


@celery.task(name="tasks.daily_exam_reminders")
def daily_exam_reminders():
    """Remind students of examinations happening today or tomorrow (email + Google Chat + in-app)."""
    with flask_app().app_context():
        from extensions import db
        from models import Booking, Slot
        from services.notify import send_email, send_gchat
        from utils import notify

        today, tomorrow = date.today(), date.today() + timedelta(days=1)
        rows = (
            Booking.query.join(Slot, Booking.slot_id == Slot.id)
            .filter(Booking.status == "Booked", Slot.date.in_([today, tomorrow]))
            .all()
        )
        per_student = {}
        for b in rows:
            per_student.setdefault(b.student, []).append(b)
        for student, items in per_student.items():
            lines_html, lines_txt = [], []
            for b in items:
                s, e = b.slot, b.exam
                when = "Today" if s.date == today else "Tomorrow"
                lines_html.append(
                    f"<li><b>{e.name}</b> ({e.course.code})<br>{when}, {s.date:%d %b %Y} {s.start_time:%H:%M}-"
                    f"{s.end_time:%H:%M}<br>Examiner: {s.examiner.name}"
                    + (f"<br>Meeting: {s.meeting_link}" if s.meeting_link else "")
                    + f"<br>Instructions: {e.instructions or 'None'}</li>"
                )
                lines_txt.append(
                    f"• {e.name} - {when} {s.date:%d %b} {s.start_time:%H:%M} | Examiner: {s.examiner.name} | "
                    f"Instructions: {e.instructions or 'None'}"
                )
                notify(student.id, f"Reminder: {e.name} {when.lower()} at {s.start_time:%H:%M}")
            send_email(
                student.email,
                "Examination reminder",
                f"<p>Hi {student.name},</p><p>Your upcoming examination(s):</p><ul>{''.join(lines_html)}</ul>",
            )
            send_gchat(f"*Exam reminder for {student.name}*\n" + "\n".join(lines_txt))
        db.session.commit()
        return f"Reminders sent to {len(per_student)} student(s)"


@celery.task(name="tasks.monthly_report")
def monthly_report(year=None, month=None):
    """Generate the monthly HTML report, save it and email it to the admin."""
    with flask_app().app_context():
        from flask import current_app
        from models import User
        from services.notify import send_email
        from services.reports import monthly_stats, render_html

        if not year or not month:
            prev = date.today().replace(day=1) - timedelta(days=1)
            year, month = prev.year, prev.month
        stats = monthly_stats(year, month)
        html = render_html(stats)
        path = os.path.join(current_app.config["REPORT_DIR"], f"report_{year}_{month:02d}.html")
        with open(path, "w", encoding="utf-8") as f:
            f.write(html)
        admin = User.query.filter_by(role="admin").first()
        send_email(admin.email, f"Monthly Examination Report - {stats['label']}", html)
        return os.path.basename(path)


@celery.task(name="tasks.export_history_csv")
def export_history_csv(export_id):
    """User-triggered: export a student's examination history as CSV, then notify them."""
    with flask_app().app_context():
        from flask import current_app
        from extensions import db
        from models import Booking, Export
        from utils import notify

        exp = db.session.get(Export, export_id)
        try:
            rows = Booking.query.filter_by(student_id=exp.student_id).order_by(Booking.id).all()
            fname = f"history_{exp.student_id}_{uuid.uuid4().hex[:8]}.csv"
            with open(
                os.path.join(current_app.config["EXPORT_DIR"], fname),
                "w",
                newline="",
                encoding="utf-8",
            ) as f:
                w = csv.writer(f)
                w.writerow(
                    [
                        "Student ID",
                        "Examination Name",
                        "Course",
                        "Examination Date",
                        "Examiner",
                        "Marks Obtained",
                        "Booking Status",
                    ]
                )
                for b in rows:
                    ev = b.evaluation
                    marks = (
                        ev.total_marks
                        if ev and ev.status == "Submitted" and b.exam.results_published
                        else ""
                    )
                    w.writerow(
                        [
                            b.student_id,
                            b.exam.name,
                            f"{b.exam.course.code} - {b.exam.course.name}",
                            b.slot.date.isoformat(),
                            b.slot.examiner.name,
                            marks,
                            b.status,
                        ]
                    )
            exp.status, exp.filename, exp.finished_at = "Done", fname, datetime.now()
            notify(exp.student_id, "Your examination history CSV export is ready to download.")
        except Exception:
            exp.status = "Failed"
            notify(exp.student_id, "Your examination history export failed. Please try again.")
            db.session.commit()
            raise
        db.session.commit()
        return fname


@celery.task(name="tasks.send_result_emails")
def send_result_emails(exam_id):
    with flask_app().app_context():
        from models import Booking, Evaluation, Exam
        from services.notify import send_email

        exam = Exam.query.get(exam_id)
        evs = (
            Evaluation.query.join(Booking, Evaluation.booking_id == Booking.id)
            .filter(Booking.exam_id == exam_id, Evaluation.status == "Submitted")
            .all()
        )
        for ev in evs:
            u = ev.booking.student
            send_email(
                u.email,
                f"Results published: {exam.name}",
                f"<p>Hi {u.name},</p><p>Your result for <b>{exam.name}</b> is now available: "
                f"<b>{ev.total_marks}/{exam.max_marks}</b>. Log in to view examiner feedback.</p>",
            )
        return len(evs)
