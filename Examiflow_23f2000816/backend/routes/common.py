"""Endpoints shared by all roles: courses, examinations, rubrics, schedules and notifications."""

import hashlib
from flask import Blueprint, g, request
from extensions import db
from models import Course, Exam, Slot, Booking, Notification, ACTIVE
from utils import ok, auth_required, get_or_404, cached, ApiError

bp = Blueprint("common", __name__, url_prefix="/api")


@bp.get("/courses")
@auth_required()
def courses():
    q = Course.query
    if g.user.role != "admin":
        q = q.filter_by(status="Active")
    return ok([c.to_dict() for c in q.order_by(Course.code).all()])


def _visible(exam):
    u = g.user
    if u.role == "admin":
        return True
    if u.role == "examiner":
        return any(e.id == u.id for e in exam.examiners)
    return exam.status != "Draft"


@bp.get("/exams")
@auth_required()
def exams():
    args = {k: request.args.get(k, "").strip() for k in ("q", "type", "status", "course_id")}
    scope = (
        "all"
        if g.user.role == "admin"
        else (f"ex{g.user.id}" if g.user.role == "examiner" else "stu")
    )
    key = "exams:list:%s:%s" % (scope, hashlib.md5(repr(sorted(args.items())).encode()).hexdigest())

    def build():
        q = Exam.query.join(Course)
        if args["q"]:
            like = f"%{args['q']}%"
            q = q.filter(Exam.name.ilike(like) | Course.name.ilike(like) | Course.code.ilike(like))
        if args["type"]:
            q = q.filter(Exam.exam_type == args["type"])
        if args["status"]:
            q = q.filter(Exam.status == args["status"])
        if args["course_id"].isdigit():
            q = q.filter(Exam.course_id == int(args["course_id"]))
        return [e.to_dict() for e in q.order_by(Exam.id.desc()).all() if _visible(e)]

    data = cached(key, build)
    if g.user.role == "student":  # personalise after caching
        mine = {
            b.exam_id: b
            for b in Booking.query.filter_by(student_id=g.user.id)
            .filter(Booking.status.in_(ACTIVE))
            .all()
        }
        data = [
            dict(
                e,
                my_booking=(
                    {
                        "id": mine[e["id"]].id,
                        "status": mine[e["id"]].status,
                        "slot_id": mine[e["id"]].slot_id,
                    }
                    if e["id"] in mine
                    else None
                ),
            )
            for e in data
        ]
    return ok(data)


@bp.get("/exams/<int:eid>")
@auth_required()
def exam_detail(eid):
    e = get_or_404(Exam, eid, "Examination")
    if not _visible(e):
        raise ApiError("Examination not available", 404)
    return ok(e.to_dict())


@bp.get("/exams/<int:eid>/rubrics")
@auth_required()
def rubrics(eid):
    e = get_or_404(Exam, eid, "Examination")
    if not _visible(e):
        raise ApiError("Examination not available", 404)
    return ok(cached(f"rubrics:{eid}", lambda: [r.to_dict() for r in e.rubrics]))


@bp.get("/exams/<int:eid>/schedule")
@auth_required()
def schedule(eid):
    e = get_or_404(Exam, eid, "Examination")
    if not _visible(e):
        raise ApiError("Examination not available", 404)

    def build():
        s = Slot.query.filter_by(exam_id=eid).order_by(Slot.date, Slot.start_time).all()
        return [x.to_dict() for x in s]

    data = cached(f"schedule:{eid}", build)
    if g.user.role == "student":
        data = [s for s in data if s["status"] in ("Available", "Full")]
    elif g.user.role == "examiner":
        data = [s for s in data if s["examiner_id"] == g.user.id]
    return ok(data)


@bp.get("/notifications")
@auth_required()
def notifications():
    rows = (
        Notification.query.filter_by(user_id=g.user.id)
        .order_by(Notification.id.desc())
        .limit(30)
        .all()
    )
    return ok(
        {
            "items": [n.to_dict() for n in rows],
            "unread": Notification.query.filter_by(user_id=g.user.id, read=False).count(),
        }
    )


@bp.post("/notifications/read")
@auth_required()
def mark_read():
    Notification.query.filter_by(user_id=g.user.id, read=False).update({"read": True})
    db.session.commit()
    return ok(message="Marked as read")
