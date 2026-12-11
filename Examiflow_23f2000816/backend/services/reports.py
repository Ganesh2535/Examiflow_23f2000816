"""Statistics and HTML for the monthly examination report."""

from datetime import date, datetime
from sqlalchemy import func
from extensions import db
from models import Booking, Slot, Evaluation, User, ACTIVE


def month_range(year, month):
    start = date(year, month, 1)
    end = date(year + (month == 12), (month % 12) + 1, 1)
    return start, end


def monthly_stats(year, month):
    start, end = month_range(year, month)
    ds, de = datetime.combine(start, datetime.min.time()), datetime.combine(
        end, datetime.min.time()
    )

    done = (
        db.session.query(Booking)
        .join(Slot, Booking.slot_id == Slot.id)
        .filter(Booking.status == "Completed", Slot.date >= start, Slot.date < end)
    )
    exams_conducted = len({b.exam_id for b in done})
    completed_bookings = done.count()

    evals = Evaluation.query.filter(
        Evaluation.status == "Submitted",
        Evaluation.evaluation_date >= ds,
        Evaluation.evaluation_date < de,
    )
    students_evaluated = len({e.student_id for e in evals})

    pending = (
        db.session.query(Booking)
        .join(Slot, Booking.slot_id == Slot.id)
        .outerjoin(Evaluation, Evaluation.booking_id == Booking.id)
        .filter(
            Booking.status.in_(ACTIVE),
            Slot.date < end,
            (Evaluation.id.is_(None)) | (Evaluation.status != "Submitted"),
        )
        .count()
    )

    top = (
        db.session.query(User.name, func.count(Evaluation.id))
        .join(Evaluation, Evaluation.examiner_id == User.id)
        .filter(
            Evaluation.status == "Submitted",
            Evaluation.evaluation_date >= ds,
            Evaluation.evaluation_date < de,
        )
        .group_by(User.id)
        .order_by(func.count(Evaluation.id).desc())
        .limit(5)
        .all()
    )

    return dict(
        year=year,
        month=month,
        label=start.strftime("%B %Y"),
        exams_conducted=exams_conducted,
        students_evaluated=students_evaluated,
        completed_bookings=completed_bookings,
        pending_evaluations=pending,
        top_examiners=[dict(name=n, evaluations=c) for n, c in top],
    )


def render_html(s):
    rows = (
        "".join(
            f"<tr><td>{i}</td><td>{e['name']}</td><td>{e['evaluations']}</td></tr>"
            for i, e in enumerate(s["top_examiners"], 1)
        )
        or "<tr><td colspan='3'>No evaluations this month</td></tr>"
    )
    cards = [
        ("Examinations conducted", s["exams_conducted"]),
        ("Students evaluated", s["students_evaluated"]),
        ("Completed bookings", s["completed_bookings"]),
        ("Pending evaluations", s["pending_evaluations"]),
    ]
    tiles = "".join(
        f"<td style='padding:14px;border:1px solid #dee2e6;text-align:center'>"
        f"<div style='font-size:28px;font-weight:700;color:#0d6efd'>{v}</div>"
        f"<div style='color:#6c757d;font-size:13px'>{k}</div></td>"
        for k, v in cards
    )
    return f"""<html><body style="font-family:Arial,sans-serif;max-width:680px;margin:auto">
<h2 style="color:#0d6efd">Examination Report &ndash; {s['label']}</h2>
<table width="100%" cellspacing="8"><tr>{tiles}</tr></table>
<h3>Most active examiners</h3>
<table width="100%" border="1" cellpadding="8" style="border-collapse:collapse;border-color:#dee2e6">
<tr style="background:#f8f9fa"><th>#</th><th>Examiner</th><th>Evaluations</th></tr>{rows}</table>
<p style="color:#6c757d;font-size:12px">Generated {datetime.now():%d %b %Y %H:%M} by Examination Management Portal.</p>
</body></html>"""
