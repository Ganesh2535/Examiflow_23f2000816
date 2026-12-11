"""Examiner endpoints: slots, booked students and evaluation."""

from datetime import date, datetime
from flask import Blueprint, g, request
from extensions import db, cache
from models import Exam, Slot, Booking, Evaluation, EvaluationScore, ACTIVE, compute_total
from utils import ok, ApiError, body, auth_required, get_or_404, to_num

bp = Blueprint("examiner", __name__, url_prefix="/api/examiner")
examiner_only = auth_required("examiner")


def invalidate(eid):
    cache.invalidate("exams:", f"schedule:{eid}")


def _my_exam(eid):
    e = get_or_404(Exam, eid, "Examination")
    if g.user not in e.examiners:
        raise ApiError("You are not assigned to this examination", 403)
    return e


def _pending_for(user_id):
    return (
        Booking.query.join(Slot, Booking.slot_id == Slot.id)
        .filter(Slot.examiner_id == user_id, Booking.status.in_(ACTIVE))
        .all()
    )


def _pending_count(bookings):
    return sum(1 for b in bookings if not b.evaluation or b.evaluation.status != "Submitted")


@bp.get("/dashboard")
@examiner_only
def dashboard():
    exams = [e for e in Exam.query.order_by(Exam.id.desc()).all() if g.user in e.examiners]
    slots = Slot.query.filter_by(examiner_id=g.user.id).all()
    bks = _pending_for(g.user.id)
    return ok(
        dict(
            exams=[e.to_dict() for e in exams],
            slots_created=len(slots),
            booked_students=len(bks),
            pending_evaluations=_pending_count(bks),
            upcoming=[
                s.to_dict()
                for s in sorted(slots, key=lambda s: (s.date, s.start_time))
                if s.date >= date.today() and s.status in ("Available", "Full")
            ][:6],
        )
    )


def _editable(s):
    return (
        s.status in ("Available", "Full")
        and not s.exam.booking_open
        and not s.active_bookings()
        and s.exam.status != "Completed"
    )


@bp.get("/slots")
@examiner_only
def slots():
    q = Slot.query.filter_by(examiner_id=g.user.id)
    if (request.args.get("exam_id") or "").isdigit():
        q = q.filter_by(exam_id=int(request.args["exam_id"]))
    return ok(
        [
            dict(s.to_dict(), editable=_editable(s))
            for s in q.order_by(Slot.date, Slot.start_time).all()
        ]
    )


def _parse(d, exam):
    try:
        day = date.fromisoformat(d.get("date"))
        st = datetime.strptime(d.get("start_time"), "%H:%M").time()
        en = datetime.strptime(d.get("end_time"), "%H:%M").time()
    except (TypeError, ValueError):
        raise ApiError("Valid date, start time and end time are required")
    if day < date.today():
        raise ApiError("Slot date cannot be in the past")
    if en <= st:
        raise ApiError("End time must be after start time")
    cap = to_num(d.get("capacity", 1), "Capacity", 1, 500, integer=True)
    link = (d.get("meeting_link") or "").strip() or None
    if link and not link.lower().startswith(("http://", "https://")):
        raise ApiError("Meeting link must start with http:// or https://")
    return day, st, en, cap, link


def _check_overlap(user_id, day, st, en, ignore=None):
    q = Slot.query.filter(
        Slot.examiner_id == user_id,
        Slot.date == day,
        Slot.status != "Cancelled",
        Slot.start_time < en,
        Slot.end_time > st,
    )
    if ignore:
        q = q.filter(Slot.id != ignore)
    if q.first():
        raise ApiError("You already have a slot overlapping this time")


@bp.post("/exams/<int:eid>/slots")
@examiner_only
def slot_create(eid):
    e = _my_exam(eid)
    if not e.slot_window_open():
        raise ApiError("Slot creation is not open for this examination right now")
    day, st, en, cap, link = _parse(body(), e)
    _check_overlap(g.user.id, day, st, en)
    s = Slot(
        exam_id=e.id,
        examiner_id=g.user.id,
        date=day,
        start_time=st,
        end_time=en,
        capacity=cap,
        available=cap,
        meeting_link=link,
    )
    db.session.add(s)
    db.session.commit()
    invalidate(eid)
    return ok(s.to_dict(), "Slot created", 201)


@bp.put("/slots/<int:sid>")
@examiner_only
def slot_update(sid):
    s = get_or_404(Slot, sid, "Slot")
    if s.examiner_id != g.user.id:
        raise ApiError("Not your slot", 403)
    if not _editable(s):
        raise ApiError("Slot can no longer be edited (booking has begun or students are booked)")
    day, st, en, cap, link = _parse(body(), s.exam)
    _check_overlap(g.user.id, day, st, en, ignore=s.id)
    s.date, s.start_time, s.end_time, s.capacity, s.available, s.meeting_link = (
        day,
        st,
        en,
        cap,
        cap,
        link,
    )
    s.status = "Available"
    db.session.commit()
    invalidate(s.exam_id)
    return ok(s.to_dict(), "Slot updated")


@bp.delete("/slots/<int:sid>")
@examiner_only
def slot_delete(sid):
    s = get_or_404(Slot, sid, "Slot")
    if s.examiner_id != g.user.id:
        raise ApiError("Not your slot", 403)
    if not _editable(s):
        raise ApiError("Slot can no longer be removed (booking has begun or students are booked)")
    eid = s.exam_id
    db.session.delete(s)
    db.session.commit()
    invalidate(eid)
    return ok(message="Slot removed")


@bp.get("/bookings")
@examiner_only
def bookings():
    q = Booking.query.join(Slot, Booking.slot_id == Slot.id).filter(
        Slot.examiner_id == g.user.id, Booking.status.in_(ACTIVE)
    )
    if (request.args.get("exam_id") or "").isdigit():
        q = q.filter(Booking.exam_id == int(request.args["exam_id"]))
    return ok([b.to_dict() for b in q.order_by(Slot.date, Slot.start_time).all()])


def _my_booking(bid):
    b = get_or_404(Booking, bid, "Booking")
    if b.slot.examiner_id != g.user.id:
        raise ApiError("You can only evaluate students booked into your own slots", 403)
    if b.status not in ACTIVE:
        raise ApiError("Booking is not active")
    return b


@bp.get("/bookings/<int:bid>/evaluation")
@examiner_only
def evaluation_get(bid):
    b = _my_booking(bid)
    return ok(
        dict(
            booking=b.to_dict(),
            rubrics=[r.to_dict() for r in b.exam.rubrics],
            evaluation=b.evaluation.to_dict() if b.evaluation else None,
        )
    )


@bp.post("/bookings/<int:bid>/evaluate")
@examiner_only
def evaluate(bid):
    b = _my_booking(bid)
    d, exam = body(), b.exam
    if exam.results_published and b.evaluation and b.evaluation.status == "Submitted":
        raise ApiError("Results are already published; evaluation is locked")
    rubrics = {r.id: r for r in exam.rubrics}
    if not rubrics:
        raise ApiError("No rubric defined for this examination")
    submit = bool(d.get("submit"))
    given = {}
    for item in d.get("scores") or []:
        rid = int(item.get("rubric_id", 0))
        if rid not in rubrics:
            raise ApiError("Unknown rubric criterion")
        given[rid] = to_num(
            item.get("marks"), rubrics[rid].criterion + " marks", 0, rubrics[rid].max_marks
        )
    if submit and set(given) != set(rubrics):
        raise ApiError("Enter marks for every criterion before submitting")
    ev = b.evaluation or Evaluation(booking_id=b.id, student_id=b.student_id, examiner_id=g.user.id)
    db.session.add(ev)
    ev.scores.clear()
    db.session.flush()
    for rid, m in given.items():
        ev.scores.append(EvaluationScore(rubric_id=rid, marks=m))
    db.session.flush()
    db.session.refresh(ev)
    ev.remarks = (d.get("remarks") or "").strip()
    if submit and not ev.remarks:
        raise ApiError("Remarks are required when submitting")
    ev.total_marks = compute_total(ev, exam)
    ev.status = "Submitted" if submit else "Draft"
    ev.evaluation_date = datetime.now()
    if submit:
        b.status = "Completed"
    db.session.commit()
    return ok(ev.to_dict(), "Evaluation submitted" if submit else "Draft saved")


@bp.post("/exams/<int:eid>/complete")
@examiner_only
def complete(eid):
    e = _my_exam(eid)
    mine = (
        Slot.query.filter_by(exam_id=eid, examiner_id=g.user.id)
        .filter(Slot.status != "Cancelled")
        .all()
    )
    if not mine:
        raise ApiError("You have no slots for this examination")
    bks = [b for s in mine for b in s.active_bookings()]
    pending = _pending_count(bks)
    if pending:
        raise ApiError(f"{pending} evaluation(s) are still pending")
    for s in mine:
        s.status = "Completed"
    others = Slot.query.filter(Slot.exam_id == eid, Slot.status.in_(("Available", "Full"))).count()
    if not others:
        e.status, e.slot_creation_open, e.booking_open = "Completed", False, False
    db.session.commit()
    invalidate(eid)
    return ok(
        e.to_dict(),
        (
            "Examination marked as completed"
            if e.status == "Completed"
            else "Your slots are completed; the examination stays open for other examiners"
        ),
    )
