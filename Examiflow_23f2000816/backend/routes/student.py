"""Student endpoints: dashboard, booking, cancelling, results and the CSV export."""

from datetime import date, datetime
from flask import Blueprint, g, current_app, send_from_directory
from sqlalchemy import update
from extensions import db, cache
from models import Slot, Booking, Evaluation, Export, Exam, ACTIVE, refresh_slot
from utils import ok, ApiError, body, auth_required, get_or_404, notify

bp = Blueprint("student", __name__, url_prefix="/api/student")
student_only = auth_required("student")


def invalidate(eid):
    cache.invalidate(f"schedule:{eid}")


@bp.get("/dashboard")
@student_only
def dashboard():
    bks = Booking.query.filter_by(student_id=g.user.id).order_by(Booking.id.desc()).all()
    active = [b for b in bks if b.status in ACTIVE]
    booked_exam_ids = {b.exam_id for b in active}
    open_exams = [
        e
        for e in Exam.query.filter_by(status="Booking Open").all()
        if e.booking_window_open() and e.id not in booked_exam_ids
    ]
    avail_slots = Slot.query.filter(
        Slot.exam_id.in_([e.id for e in open_exams] or [0]),
        Slot.status == "Available",
        Slot.date >= date.today(),
    ).count()
    today = date.today()
    upcoming = [b for b in active if b.status == "Booked" and b.slot.date >= today]
    upcoming.sort(key=lambda b: (b.slot.date, b.slot.start_time))
    return ok(
        dict(
            available_exams=[e.to_dict() for e in open_exams],
            available_slots=avail_slots,
            upcoming=[b.to_dict() for b in upcoming],
            booked=[b.to_dict() for b in active],
            results=_results(),
        )
    )


@bp.post("/bookings")
@student_only
def book():
    slot = get_or_404(Slot, int(body().get("slot_id") or 0), "Slot")
    exam = slot.exam
    if not exam.booking_window_open():
        raise ApiError("Booking is not open for this examination")
    if slot.status != "Available":
        raise ApiError(
            "This slot is not available" if slot.status != "Full" else "This slot is full"
        )
    if Booking.query.filter(
        Booking.student_id == g.user.id, Booking.exam_id == exam.id, Booking.status.in_(ACTIVE)
    ).first():
        raise ApiError("You already have a booking for this examination", 409)
    clash = (
        Booking.query.join(Slot, Booking.slot_id == Slot.id)
        .filter(
            Booking.student_id == g.user.id,
            Booking.status == "Booked",
            Slot.date == slot.date,
            Slot.start_time < slot.end_time,
            Slot.end_time > slot.start_time,
        )
        .first()
    )
    if clash:
        raise ApiError("This slot clashes with another examination you have booked")
    # Atomic seat reservation: prevents overbooking under concurrency.
    res = db.session.execute(
        update(Slot)
        .where(Slot.id == slot.id, Slot.available > 0, Slot.status == "Available")
        .values(available=Slot.available - 1)
    )
    if res.rowcount == 0:
        db.session.rollback()
        raise ApiError("Sorry, this slot has just been filled", 409)
    b = Booking(student_id=g.user.id, slot_id=slot.id, exam_id=exam.id)
    db.session.add(b)
    db.session.flush()
    db.session.refresh(slot)
    if slot.available == 0:
        slot.status = "Full"
    notify(g.user.id, f"Booking confirmed: {exam.name} on {slot.date} at {slot.start_time:%H:%M}")
    notify(
        slot.examiner_id,
        f"{g.user.name} booked your {exam.name} slot on {slot.date} {slot.start_time:%H:%M}",
    )
    db.session.commit()
    invalidate(exam.id)
    return ok(b.to_dict(), "Slot booked successfully", 201)


@bp.get("/bookings")
@student_only
def my_bookings():
    rows = Booking.query.filter_by(student_id=g.user.id).order_by(Booking.id.desc()).all()
    out = []
    for b in rows:
        d = b.to_dict()
        d["can_cancel"] = b.status == "Booked" and b.exam.booking_window_open()
        d["results_published"] = b.exam.results_published
        if not b.exam.results_published:
            d["total_marks"] = None
        out.append(d)
    return ok(out)


@bp.delete("/bookings/<int:bid>")
@student_only
def cancel(bid):
    b = get_or_404(Booking, bid, "Booking")
    if b.student_id != g.user.id:
        raise ApiError("Not your booking", 403)
    if b.status != "Booked":
        raise ApiError("Only active bookings can be cancelled")
    if b.exam.book_end and datetime.now() > b.exam.book_end:
        raise ApiError("The booking deadline has passed; cancellation is no longer possible")
    if b.evaluation:
        raise ApiError("This examination has already been evaluated")
    b.status = "Cancelled"
    db.session.flush()
    refresh_slot(b.slot)
    notify(g.user.id, f"Booking cancelled: {b.exam.name}")
    notify(b.slot.examiner_id, f"{g.user.name} cancelled their {b.exam.name} booking")
    db.session.commit()
    invalidate(b.exam_id)
    return ok(message="Booking cancelled")


def _results():
    rows = (
        Evaluation.query.join(Booking, Evaluation.booking_id == Booking.id)
        .join(Exam, Booking.exam_id == Exam.id)
        .filter(
            Evaluation.student_id == g.user.id,
            Evaluation.status == "Submitted",
            Exam.results_published.is_(True),
        )
        .order_by(Evaluation.id.desc())
        .all()
    )
    return [
        dict(
            evaluation=e.to_dict(),
            exam_name=e.booking.exam.name,
            course_code=e.booking.exam.course.code,
            max_marks=e.booking.exam.max_marks,
            examiner_name=e.booking.slot.examiner.name,
            date=e.booking.slot.date.isoformat(),
        )
        for e in rows
    ]


@bp.get("/results")
@student_only
def results():
    return ok(_results())


# --------------------------------------------------------------- CSV export
@bp.post("/exports")
@student_only
def export_start():
    exp = Export(student_id=g.user.id)
    db.session.add(exp)
    db.session.commit()
    try:
        import tasks

        tasks.export_history_csv.delay(exp.id)
    except Exception as e:  # noqa
        exp.status = "Failed"
        db.session.commit()
        raise ApiError(f"Could not queue export job (is Redis/Celery running?): {e}", 503)
    return ok(exp.to_dict(), "Export started. You'll get a notification when it is ready.", 202)


@bp.get("/exports")
@student_only
def export_list():
    rows = Export.query.filter_by(student_id=g.user.id).order_by(Export.id.desc()).limit(10).all()
    return ok([r.to_dict() for r in rows])


@bp.get("/exports/<int:xid>/download")
@student_only
def export_download(xid):
    x = get_or_404(Export, xid, "Export")
    if x.student_id != g.user.id or x.status != "Done":
        raise ApiError("Export not available", 404)
    return send_from_directory(current_app.config["EXPORT_DIR"], x.filename, as_attachment=True)
