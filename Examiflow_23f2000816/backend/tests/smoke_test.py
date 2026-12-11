"""End-to-end API smoke test (uses a temp DB; Redis optional).  Run: python tests/smoke_test.py"""

import os, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(tmp, "t.db")
from datetime import date, datetime, timedelta
from config import Config

Config.EXPORT_DIR, Config.REPORT_DIR, Config.OUTBOX_DIR = (
    os.path.join(tmp, x) for x in ("e", "r", "o")
)
Config.SQLALCHEMY_DATABASE_URI = os.environ["DATABASE_URL"]
from app import create_app

app = create_app()
c = app.test_client()


def call(method, url, tok=None, **json):
    r = getattr(c, method)(
        url, json=json or None, headers={"Authorization": f"Bearer {tok}"} if tok else {}
    )
    return r.status_code, (r.get_json() or {})


def need(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        sys.exit(1)


s, r = call("post", "/api/auth/login", email="admin@emp.local", password="Admin@123")
need(s == 200, "admin login")
A = r["data"]["token"]
s, r = call("post", "/api/admin/courses", A, code="cs101", name="Intro", credits=3)
need(s == 201, "create course")
cid = r["data"]["id"]
now = datetime.now()
fmt = lambda d: d.strftime("%Y-%m-%dT%H:%M")
s, r = call(
    "post",
    "/api/admin/exams",
    A,
    course_id=cid,
    name="Viva 1",
    exam_type="Viva",
    duration=15,
    max_marks=100,
    instructions="Bring ID",
    slot_start=fmt(now - timedelta(days=1)),
    slot_end=fmt(now + timedelta(days=5)),
    book_start=fmt(now - timedelta(days=1)),
    book_end=fmt(now + timedelta(days=5)),
)
need(s == 201, "create exam")
eid = r["data"]["id"]
s, r = call(
    "post",
    "/api/admin/examiners",
    A,
    name="Dr X",
    email="x@emp.local",
    password="secret1",
    department="CS",
)
need(s == 201, "add examiner")
xid = r["data"]["id"]
s, r = call("post", "/api/admin/examiners", A, name="Dr Y", email="y@emp.local", password="secret1")
yid = r["data"]["id"]
s, r = call("post", f"/api/admin/exams/{eid}/control", A, action="open_slots")
need(s == 400, "cannot open slots w/o examiner")
call("put", f"/api/admin/exams/{eid}/examiners", A, examiner_ids=[xid, yid])
s, r = call("post", f"/api/admin/exams/{eid}/control", A, action="open_slots")
need(s == 200 and r["data"]["status"] == "Slot Creation", "open slot creation")
s, r = call(
    "post", f"/api/admin/exams/{eid}/rubrics", A, criterion="Knowledge", max_marks=10, weightage=60
)
need(s == 201, "rubric 1")
call("post", f"/api/admin/exams/{eid}/rubrics", A, criterion="Delivery", max_marks=10, weightage=40)
s, r = call("post", "/api/auth/login", email="x@emp.local", password="secret1")
X = r["data"]["token"]
day = (date.today() + timedelta(days=2)).isoformat()
s, r = call(
    "post",
    f"/api/examiner/exams/{eid}/slots",
    X,
    date=day,
    start_time="10:00",
    end_time="10:30",
    capacity=1,
)
need(s == 201, "examiner creates slot")
sid = r["data"]["id"]
s, r = call(
    "post",
    f"/api/examiner/exams/{eid}/slots",
    X,
    date=day,
    start_time="10:15",
    end_time="10:45",
    capacity=1,
)
need(s == 400, "overlap rejected")
s, r = call(
    "post",
    f"/api/examiner/exams/{eid}/slots",
    X,
    date=day,
    start_time="11:00",
    end_time="11:30",
    capacity=1,
)
sid2 = r["data"]["id"]
s, r = call(
    "post", "/api/auth/register", name="Stu", email="s@x.com", password="secret1", roll_no="R1"
)
need(s == 201, "student register")
S = r["data"]["token"]
s, r = call("post", "/api/auth/register", name="Stu2", email="s2@x.com", password="secret1")
S2 = r["data"]["token"]
s, r = call("post", "/api/student/bookings", S, slot_id=sid)
need(s == 400, "booking blocked before booking opens")
s, r = call("post", f"/api/admin/exams/{eid}/control", A, action="open_booking")
need(s == 200 and r["data"]["status"] == "Booking Open", "open booking")
s, r = call(
    "put",
    f"/api/examiner/slots/{sid}",
    X,
    date=day,
    start_time="10:00",
    end_time="10:20",
    capacity=1,
)
need(s == 400, "slot locked after booking opens")
s, r = call("post", "/api/student/bookings", S, slot_id=sid)
need(s == 201, "student books")
bid = r["data"]["id"]
s, r = call("post", "/api/student/bookings", S, slot_id=sid2)
need(s == 409, "one booking per exam")
s, r = call("post", "/api/student/bookings", S2, slot_id=sid)
need(s == 400 and "full" in r["error"].lower(), "no overbooking / slot Full")
s, r = call("get", f"/api/exams/{eid}/schedule", S2)
need(any(x["status"] == "Full" for x in r["data"]), "slot marked Full")
s, r = call("get", "/api/exams?q=viva", S)
need(s == 200 and r["data"][0]["my_booking"], "student exam search + my_booking")
s, r = call("put", f"/api/admin/bookings/{bid}/reschedule", A, slot_id=sid2)
need(s == 200, "admin reschedules booking")
s, r = call("delete", f"/api/student/bookings/{bid}", S)
need(s == 200, "student cancels")
s, r = call("post", "/api/student/bookings", S, slot_id=sid)
need(s == 201, "rebook after cancel")
bid = r["data"]["id"]
s, r = call("get", "/api/examiner/bookings", X)
need(len(r["data"]) == 1, "examiner sees booked student")
s, r = call("post", "/api/auth/login", email="y@emp.local", password="secret1")
Y = r["data"]["token"]
s, r = call("post", f"/api/examiner/bookings/{bid}/evaluate", Y, scores=[], submit=True)
need(s == 403, "other examiner cannot evaluate")
rub = call("get", f"/api/exams/{eid}/rubrics", X)[1]["data"]
s, r = call(
    "post",
    f"/api/examiner/bookings/{bid}/evaluate",
    X,
    scores=[{"rubric_id": rub[0]["id"], "marks": 11}],
    submit=False,
)
need(s == 400, "marks above max rejected")
s, r = call(
    "post",
    f"/api/examiner/bookings/{bid}/evaluate",
    X,
    remarks="Good",
    scores=[{"rubric_id": rub[0]["id"], "marks": 8}, {"rubric_id": rub[1]["id"], "marks": 10}],
    submit=True,
)
need(s == 200 and r["data"]["total_marks"] == 88.0, "evaluation total = 88 (weighted)")
s, r = call("get", "/api/student/results", S)
need(r["data"] == [], "results hidden before publish")
s, r = call("post", f"/api/examiner/exams/{eid}/complete", X)
need(s == 200, "examiner completes (their slots)")
s, r = call("post", f"/api/admin/exams/{eid}/publish", A)
need(s == 200, "admin publishes")
s, r = call("get", "/api/student/results", S)
need(r["data"][0]["evaluation"]["remarks"] == "Good", "student sees result + remarks")
import tasks

tasks.flask_app = lambda: app
s, r = call("post", "/api/student/exports", S)
print("INFO export queue status", s, "(503 expected without Redis broker)")
from models import Export
from extensions import db

with app.app_context():
    x = Export(student_id=2)
    db.session.add(x)
    db.session.commit()
    xid_ = x.id
print("PASS csv task:", tasks.export_history_csv(xid_))
print("PASS monthly report:", tasks.monthly_report(date.today().year, date.today().month))
print("PASS reminders:", tasks.daily_exam_reminders())
s, r = call("get", "/api/admin/analytics", A)
need(s == 200, "analytics")
s, r = call("get", "/api/admin/stats", A)
need(r["data"]["bookings"] == 2, "stats")
s, r = call("get", "/api/admin/search?q=stu", A)
need(len(r["data"]["students"]) == 2, "admin search")
s, r = call("get", "/api/admin/stats", S)
need(s == 403, "RBAC blocks student from admin")
print("ALL OK")
