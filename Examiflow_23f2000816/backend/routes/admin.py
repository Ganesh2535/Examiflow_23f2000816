"""Admin endpoints: dashboard, courses, examinations, rubrics, people, slots, bookings, search and reports."""

import os
import re
from datetime import date, datetime, timedelta
from flask import Blueprint, current_app, send_from_directory, request
from sqlalchemy import func, or_
from extensions import db, cache
from models import User, Course, Exam, Rubric, Slot, Booking, Evaluation, ACTIVE, refresh_slot
from utils import ok, ApiError, body, auth_required, get_or_404, parse_dt, to_num, notify
from routes.auth import EMAIL_RE

bp = Blueprint("admin", __name__, url_prefix="/api/admin")
admin_only = auth_required("admin")
EXAM_TYPES = ["Viva", "Practical", "Project Demo", "Assessment"]


def invalidate(exam_id=None):
    cache.invalidate("exams:")
    if exam_id:
        cache.invalidate(f"rubrics:{exam_id}", f"schedule:{exam_id}")


# ---------------------------------------------------------------- dashboard
@bp.get("/stats")
@admin_only
def stats():
    return ok(
        dict(
            courses=Course.query.count(),
            exams=Exam.query.count(),
            students=User.query.filter_by(role="student").count(),
            examiners=User.query.filter_by(role="examiner").count(),
            slots=Slot.query.count(),
            bookings=Booking.query.count(),
        )
    )


@bp.get("/analytics")
@admin_only
def analytics():
    popular = (
        db.session.query(Exam.name, func.count(Booking.id))
        .join(Booking, Booking.exam_id == Exam.id)
        .filter(Booking.status.in_(ACTIVE))
        .group_by(Exam.id)
        .order_by(func.count(Booking.id).desc())
        .limit(8)
        .all()
    )
    workload = (
        db.session.query(User.name, func.count(Booking.id))
        .select_from(User)
        .outerjoin(Slot, Slot.examiner_id == User.id)
        .outerjoin(Booking, (Booking.slot_id == Slot.id) & Booking.status.in_(ACTIVE))
        .filter(User.role == "examiner")
        .group_by(User.id)
        .all()
    )
    since = datetime.now() - timedelta(days=13)
    per_day = dict(
        db.session.query(func.date(Booking.booking_date), func.count(Booking.id))
        .filter(Booking.booking_date >= since.replace(hour=0, minute=0, second=0))
        .group_by(func.date(Booking.booking_date))
        .all()
    )
    days = [(since + timedelta(days=i)).date().isoformat() for i in range(14)]
    return ok(
        dict(
            popular=[dict(label=n, value=c) for n, c in popular],
            workload=[dict(label=n, value=c) for n, c in workload],
            trend=[dict(label=d, value=per_day.get(d, 0)) for d in days],
        )
    )


# ------------------------------------------------------------------ courses
def _course_apply(c, d):
    code, name = (d.get("code") or "").strip().upper(), (d.get("name") or "").strip()
    if not code or not name:
        raise ApiError("Course code and name are required")
    dup = Course.query.filter(Course.code == code, Course.id != (c.id or 0)).first()
    if dup:
        raise ApiError("Course code already exists", 409)
    if d.get("status", "Active") not in ("Active", "Inactive"):
        raise ApiError("Invalid status")
    c.code, c.name, c.description = code, name, d.get("description")
    c.credits = to_num(d.get("credits") or 0, "Credits", 0, 50, integer=True)
    c.status = d.get("status", "Active")


@bp.post("/courses")
@admin_only
def course_create():
    c = Course()
    _course_apply(c, body())
    db.session.add(c)
    db.session.commit()
    return ok(c.to_dict(), "Course created", 201)


@bp.put("/courses/<int:cid>")
@admin_only
def course_update(cid):
    c = get_or_404(Course, cid, "Course")
    _course_apply(c, body())
    db.session.commit()
    invalidate()
    return ok(c.to_dict(), "Course updated")


@bp.delete("/courses/<int:cid>")
@admin_only
def course_delete(cid):
    c = get_or_404(Course, cid, "Course")
    if c.exams:
        raise ApiError("Course has examinations. Mark it Inactive instead of deleting.")
    db.session.delete(c)
    db.session.commit()
    return ok(message="Course deleted")


# --------------------------------------------------------------------- exams
def _exam_apply(e, d):
    name = (d.get("name") or "").strip()
    if not name:
        raise ApiError("Examination name is required")
    course = get_or_404(Course, int(d.get("course_id") or 0), "Course")
    if d.get("exam_type") not in EXAM_TYPES:
        raise ApiError("Invalid examination type")
    e.course_id, e.name, e.exam_type = course.id, name, d["exam_type"]
    e.duration = to_num(d.get("duration"), "Duration (minutes)", 1, 1440, integer=True)
    e.max_marks = to_num(d.get("max_marks"), "Maximum marks", 1)
    e.instructions = d.get("instructions")
    e.slot_start, e.slot_end = parse_dt(d.get("slot_start"), "Slot creation start"), parse_dt(
        d.get("slot_end"), "Slot creation end"
    )
    e.book_start, e.book_end = parse_dt(d.get("book_start"), "Booking start"), parse_dt(
        d.get("book_end"), "Booking end"
    )
    if e.slot_start and e.slot_end and e.slot_end <= e.slot_start:
        raise ApiError("Slot creation end must be after its start")
    if e.book_start and e.book_end and e.book_end <= e.book_start:
        raise ApiError("Booking end must be after its start")


@bp.post("/exams")
@admin_only
def exam_create():
    e = Exam()
    _exam_apply(e, body())
    db.session.add(e)
    db.session.commit()
    invalidate()
    return ok(e.to_dict(), "Examination created", 201)


@bp.put("/exams/<int:eid>")
@admin_only
def exam_update(eid):
    e = get_or_404(Exam, eid, "Examination")
    _exam_apply(e, body())
    db.session.commit()
    invalidate(eid)
    return ok(e.to_dict(), "Examination updated")


@bp.delete("/exams/<int:eid>")
@admin_only
def exam_delete(eid):
    e = get_or_404(Exam, eid, "Examination")
    if Booking.query.filter_by(exam_id=eid).count():
        raise ApiError("Examination has bookings and cannot be deleted (history is retained).")
    db.session.delete(e)
    db.session.commit()
    invalidate(eid)
    return ok(message="Examination deleted")


@bp.post("/exams/<int:eid>/control")
@admin_only
def exam_control(eid):
    e = get_or_404(Exam, eid, "Examination")
    action = body().get("action")
    if e.status == "Completed":
        raise ApiError("Examination is completed")
    m = {
        "open_slots": ("slot_creation_open", True),
        "close_slots": ("slot_creation_open", False),
        "open_booking": ("booking_open", True),
        "close_booking": ("booking_open", False),
    }
    if action not in m:
        raise ApiError("Unknown action")
    if action == "open_slots" and not e.examiners:
        raise ApiError("Assign at least one examiner before opening slot creation")
    if action == "open_booking" and not e.rubrics:
        raise ApiError("Create the evaluation rubric before opening booking")
    setattr(e, *m[action])
    e.sync_status()
    db.session.commit()
    invalidate(eid)
    return ok(e.to_dict(), "Examination status: " + e.status)


@bp.put("/exams/<int:eid>/examiners")
@admin_only
def exam_examiners(eid):
    e = get_or_404(Exam, eid, "Examination")
    ids = body().get("examiner_ids") or []
    users = User.query.filter(
        User.id.in_(ids), User.role == "examiner", User.active.is_(True)
    ).all()
    removed = {x.id for x in e.examiners} - {u.id for u in users}
    for rid in removed:
        if Slot.query.filter_by(exam_id=eid, examiner_id=rid).first():
            raise ApiError("Cannot unassign an examiner who has slots. Reassign their slots first.")
    e.examiners = users
    db.session.commit()
    invalidate(eid)
    return ok(e.to_dict(), "Examiners updated")


@bp.post("/exams/<int:eid>/publish")
@admin_only
def publish(eid):
    e = get_or_404(Exam, eid, "Examination")
    subs = (
        Evaluation.query.join(Booking, Evaluation.booking_id == Booking.id)
        .filter(Booking.exam_id == eid, Evaluation.status == "Submitted")
        .all()
    )
    if not subs:
        raise ApiError("No submitted evaluations to publish")
    e.results_published = True
    for ev in subs:
        notify(ev.student_id, f"Results published for {e.name}: {ev.total_marks}/{e.max_marks}")
    db.session.commit()
    invalidate(eid)
    try:  # optional email notification via Celery
        import tasks

        tasks.send_result_emails.delay(eid)
    except Exception as ex:  # noqa
        current_app.logger.warning("Could not queue result emails: %s", ex)
    return ok(e.to_dict(), f"Results published for {len(subs)} student(s)")


# ------------------------------------------------------------------ rubrics
def _rubric_apply(r, d):
    c = (d.get("criterion") or "").strip()
    if not c:
        raise ApiError("Criterion name is required")
    r.criterion, r.description = c, d.get("description")
    r.max_marks = to_num(d.get("max_marks"), "Maximum marks", 0.1)
    r.weightage = to_num(d.get("weightage", 1), "Weightage", 0)


@bp.post("/exams/<int:eid>/rubrics")
@admin_only
def rubric_create(eid):
    e = get_or_404(Exam, eid, "Examination")
    r = Rubric(exam_id=e.id)
    _rubric_apply(r, body())
    db.session.add(r)
    db.session.commit()
    invalidate(eid)
    return ok(r.to_dict(), "Criterion added", 201)


@bp.put("/rubrics/<int:rid>")
@admin_only
def rubric_update(rid):
    r = get_or_404(Rubric, rid, "Rubric")
    _rubric_apply(r, body())
    db.session.commit()
    invalidate(r.exam_id)
    return ok(r.to_dict(), "Criterion updated")


@bp.delete("/rubrics/<int:rid>")
@admin_only
def rubric_delete(rid):
    r = get_or_404(Rubric, rid, "Rubric")
    if (
        r.exam.results_published
        or Evaluation.query.join(Booking).filter(Booking.exam_id == r.exam_id).first()
    ):
        raise ApiError("Evaluations already exist for this examination; rubric is locked.")
    eid = r.exam_id
    db.session.delete(r)
    db.session.commit()
    invalidate(eid)
    return ok(message="Criterion removed")


# ---------------------------------------------------------- examiners/students
def _people(role):
    q = User.query.filter_by(role=role)
    s = (request.args.get("q") or "").strip()
    if s:
        like = f"%{s}%"
        q = q.filter(
            or_(
                User.name.ilike(like),
                User.email.ilike(like),
                User.department.ilike(like),
                User.roll_no.ilike(like),
            )
        )
    return ok([u.to_dict() for u in q.order_by(User.name).all()])


@bp.get("/examiners")
@admin_only
def examiners():
    return _people("examiner")


@bp.get("/students")
@admin_only
def students():
    return _people("student")


@bp.post("/examiners")
@admin_only
def examiner_create():
    d = body()
    name, email = (d.get("name") or "").strip(), (d.get("email") or "").strip().lower()
    if not name or not EMAIL_RE.match(email):
        raise ApiError("Valid name and email are required")
    if len(d.get("password") or "") < 6:
        raise ApiError("Password must be at least 6 characters")
    if User.query.filter_by(email=email).first():
        raise ApiError("Email already registered", 409)
    u = User(
        name=name,
        email=email,
        role="examiner",
        phone=d.get("phone"),
        department=d.get("department"),
    )
    u.set_password(d["password"])
    db.session.add(u)
    db.session.commit()
    return ok(u.to_dict(), "Examiner added", 201)


@bp.put("/users/<int:uid>")
@admin_only
def user_update(uid):
    u = get_or_404(User, uid, "User")
    if u.role == "admin":
        raise ApiError("Admin cannot be modified here", 403)
    d = body()
    if "name" in d:
        if not d["name"].strip():
            raise ApiError("Name is required")
        u.name = d["name"].strip()
    for f in ("phone", "department"):
        if f in d:
            setattr(u, f, d[f])
    if "active" in d:
        u.active = bool(d["active"])
    if d.get("password"):
        if len(d["password"]) < 6:
            raise ApiError("Password must be at least 6 characters")
        u.set_password(d["password"])
    db.session.commit()
    invalidate()
    return ok(u.to_dict(), "User updated")


# -------------------------------------------------------------- slots/bookings
@bp.get("/slots")
@admin_only
def slots():
    q = Slot.query
    for f in ("exam_id", "examiner_id"):
        v = request.args.get(f)
        if v and v.isdigit():
            q = q.filter(getattr(Slot, f) == int(v))
    return ok([s.to_dict() for s in q.order_by(Slot.date.desc(), Slot.start_time).all()])


def _slot_times(d):
    try:
        return (
            date.fromisoformat(d.get("date")),
            datetime.strptime(d.get("start_time"), "%H:%M").time(),
            datetime.strptime(d.get("end_time"), "%H:%M").time(),
        )
    except (TypeError, ValueError):
        raise ApiError("Valid date, start time and end time are required")


@bp.put("/slots/<int:sid>")
@admin_only
def slot_reschedule(sid):
    s = get_or_404(Slot, sid, "Slot")
    if s.status in ("Completed", "Cancelled"):
        raise ApiError(f"A {s.status} slot cannot be changed")
    d = body()
    s.date, s.start_time, s.end_time = _slot_times(d)
    if s.end_time <= s.start_time:
        raise ApiError("End time must be after start time")
    cap = to_num(d.get("capacity", s.capacity), "Capacity", 1, 500, integer=True)
    if cap < len(s.active_bookings()):
        raise ApiError("Capacity cannot be lower than the number of booked students")
    s.capacity, s.meeting_link = cap, d.get("meeting_link")
    db.session.flush()
    refresh_slot(s)
    for b in s.active_bookings():
        notify(
            b.student_id,
            f"Your {s.exam.name} slot was rescheduled to {s.date} {s.start_time:%H:%M}",
        )
    db.session.commit()
    invalidate(s.exam_id)
    return ok(s.to_dict(), "Slot rescheduled")


@bp.put("/slots/<int:sid>/examiner")
@admin_only
def slot_examiner(sid):
    s = get_or_404(Slot, sid, "Slot")
    ex = get_or_404(User, int(body().get("examiner_id") or 0), "Examiner")
    if ex.role != "examiner" or not ex.active:
        raise ApiError("Select an active examiner")
    clash = Slot.query.filter(
        Slot.examiner_id == ex.id,
        Slot.date == s.date,
        Slot.id != s.id,
        Slot.status != "Cancelled",
        Slot.start_time < s.end_time,
        Slot.end_time > s.start_time,
    ).first()
    if clash:
        raise ApiError("That examiner has an overlapping slot at this time")
    if ex not in s.exam.examiners:
        s.exam.examiners.append(ex)
    s.examiner_id = ex.id
    for b in s.bookings:
        if b.evaluation:
            b.evaluation.examiner_id = ex.id
        if b.status in ACTIVE:
            notify(b.student_id, f"Examiner for {s.exam.name} changed to {ex.name}")
    notify(ex.id, f"You were assigned a slot for {s.exam.name} on {s.date} {s.start_time:%H:%M}")
    db.session.commit()
    invalidate(s.exam_id)
    return ok(s.to_dict(), "Examiner changed")


@bp.get("/bookings")
@admin_only
def bookings():
    q = Booking.query.join(User, Booking.student_id == User.id).join(
        Exam, Booking.exam_id == Exam.id
    )
    for f in ("exam_id", "status"):
        v = request.args.get(f)
        if v:
            q = q.filter(getattr(Booking, f) == (int(v) if f == "exam_id" else v))
    s = (request.args.get("q") or "").strip()
    if s:
        like = f"%{s}%"
        q = q.filter(
            or_(
                User.name.ilike(like),
                User.email.ilike(like),
                User.roll_no.ilike(like),
                Exam.name.ilike(like),
            )
        )
    return ok([b.to_dict() for b in q.order_by(Booking.id.desc()).all()])


@bp.put("/bookings/<int:bid>/reschedule")
@admin_only
def booking_reschedule(bid):
    b = get_or_404(Booking, bid, "Booking")
    if b.status != "Booked":
        raise ApiError("Only bookings with status 'Booked' can be rescheduled")
    new = get_or_404(Slot, int(body().get("slot_id") or 0), "Slot")
    if new.exam_id != b.exam_id:
        raise ApiError("Target slot belongs to a different examination")
    if new.id == b.slot_id:
        raise ApiError("Student is already in this slot")
    if new.status != "Available" or new.available < 1:
        raise ApiError("Target slot is not available")
    old = b.slot
    b.slot_id, b.rescheduled = new.id, True
    if b.evaluation:
        b.evaluation.examiner_id = new.examiner_id
    db.session.flush()
    db.session.refresh(old)
    db.session.refresh(new)
    refresh_slot(old)
    refresh_slot(new)
    notify(
        b.student_id,
        f"Your {b.exam.name} booking was moved to {new.date} {new.start_time:%H:%M} "
        f"with {new.examiner.name}",
    )
    db.session.commit()
    invalidate(b.exam_id)
    return ok(b.to_dict(), "Booking rescheduled")


# ----------------------------------------------------------- search / reports
@bp.get("/search")
@admin_only
def search():
    """Search students, examiners, examinations and bookings with one text box."""
    text = (request.args.get("q") or "").strip()
    if len(text) < 2:
        raise ApiError("Enter at least 2 characters")
    like = f"%{text}%"
    return ok(
        dict(
            students=_search_people("student", like),
            examiners=_search_people("examiner", like),
            exams=_search_exams(like),
            bookings=_search_bookings(like),
        )
    )


def _search_people(role, like):
    users = User.query.filter(
        User.role == role,
        or_(
            User.name.ilike(like),
            User.email.ilike(like),
            User.roll_no.ilike(like),
            User.department.ilike(like),
        ),
    )
    return [u.to_dict() for u in users.limit(10)]


def _search_exams(like):
    exams = Exam.query.join(Course).filter(
        or_(Exam.name.ilike(like), Course.name.ilike(like), Course.code.ilike(like))
    )
    return [e.to_dict() for e in exams.limit(10)]


def _search_bookings(like):
    bookings = (
        Booking.query.join(User, Booking.student_id == User.id)
        .join(Exam, Booking.exam_id == Exam.id)
        .filter(or_(User.name.ilike(like), User.email.ilike(like), Exam.name.ilike(like)))
    )
    return [b.to_dict() for b in bookings.limit(10)]


@bp.post("/reports/generate")
@admin_only
def report_generate():
    d = body()
    today = date.today()
    prev = today.replace(day=1) - timedelta(days=1)
    y, m = to_num(d.get("year", prev.year), "Year", 2000, 2100, integer=True), to_num(
        d.get("month", prev.month), "Month", 1, 12, integer=True
    )
    import tasks

    try:
        tasks.monthly_report.delay(y, m)
    except Exception as e:  # noqa
        raise ApiError(f"Could not queue job (is Redis/Celery running?): {e}", 503)
    return ok(
        message=f"Report for {m}/{y} queued. It will appear below and be emailed to the admin."
    )


@bp.get("/reports")
@admin_only
def reports():
    d = current_app.config["REPORT_DIR"]
    files = sorted(os.listdir(d), reverse=True) if os.path.isdir(d) else []
    return ok([f for f in files if f.endswith(".html")])


@bp.get("/reports/<name>")
@admin_only
def report_file(name):
    if not re.fullmatch(r"[\w\-]+\.html", name):
        raise ApiError("Invalid file", 404)
    return send_from_directory(current_app.config["REPORT_DIR"], name)
