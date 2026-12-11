"""Optional demo data:  python seed_demo.py
Creates 2 courses, 2 examiners, 2 students, 2 exams (rubrics, slots, one booking)."""

from datetime import date, datetime, time, timedelta
from app import create_app
from extensions import db
from models import User, Course, Exam, Rubric, Slot, Booking

app = create_app()
with app.app_context():
    if Course.query.first():
        raise SystemExit("Data already present - skipping.")

    def user(name, email, role, **kw):
        u = User(name=name, email=email, role=role, **kw)
        u.set_password("password123")
        db.session.add(u)
        return u

    ex1 = user("Dr. Asha Rao", "asha@emp.local", "examiner", department="Computer Science")
    ex2 = user("Prof. Vikram Shah", "vikram@emp.local", "examiner", department="Data Science")
    s1 = user("Riya Patel", "riya@emp.local", "student", roll_no="21F1001")
    s2 = user("Kabir Mehta", "kabir@emp.local", "student", roll_no="21F1002")
    c1 = Course(
        code="CS101", name="Programming Fundamentals", description="Intro to programming", credits=4
    )
    c2 = Course(code="DS201", name="Applied Data Science", description="Projects in DS", credits=4)
    db.session.add_all([c1, c2])
    db.session.flush()
    now = datetime.now()
    win = dict(
        slot_start=now - timedelta(days=1),
        slot_end=now + timedelta(days=10),
        book_start=now - timedelta(days=1),
        book_end=now + timedelta(days=10),
    )
    e1 = Exam(
        course_id=c1.id,
        name="CS101 Final Viva",
        exam_type="Viva",
        duration=20,
        max_marks=100,
        instructions="Carry a photo ID. Join 5 minutes early.",
        slot_creation_open=True,
        booking_open=True,
        status="Booking Open",
        examiners=[ex1, ex2],
        **win
    )
    e2 = Exam(
        course_id=c2.id,
        name="DS201 Project Demo",
        exam_type="Project Demo",
        duration=30,
        max_marks=50,
        instructions="Have your notebook ready.",
        status="Draft",
        examiners=[ex2],
    )
    db.session.add_all([e1, e2])
    db.session.flush()
    for e in (e1, e2):
        db.session.add_all(
            [
                Rubric(exam_id=e.id, criterion="Concept clarity", max_marks=10, weightage=50),
                Rubric(exam_id=e.id, criterion="Problem solving", max_marks=10, weightage=30),
                Rubric(exam_id=e.id, criterion="Communication", max_marks=10, weightage=20),
            ]
        )
    d = date.today() + timedelta(days=2)
    slots = [
        Slot(
            exam_id=e1.id,
            examiner_id=ex1.id,
            date=d,
            start_time=time(10, 0),
            end_time=time(10, 20),
            capacity=1,
            available=1,
        ),
        Slot(
            exam_id=e1.id,
            examiner_id=ex1.id,
            date=d,
            start_time=time(10, 30),
            end_time=time(10, 50),
            capacity=2,
            available=2,
        ),
        Slot(
            exam_id=e1.id,
            examiner_id=ex2.id,
            date=d + timedelta(days=1),
            start_time=time(14, 0),
            end_time=time(14, 20),
            capacity=3,
            available=3,
        ),
    ]
    db.session.add_all(slots)
    db.session.flush()
    db.session.add(Booking(student_id=s1.id, slot_id=slots[0].id, exam_id=e1.id))
    slots[0].available, slots[0].status = 0, "Full"
    db.session.commit()
    print("Demo data created. All demo users use password: password123")
