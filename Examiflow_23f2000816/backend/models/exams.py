"""Courses, examinations and rubrics."""

from datetime import datetime
from extensions import db
from .common import iso

exam_examiners = db.Table(
    "exam_examiners",
    db.Column("exam_id", db.Integer, db.ForeignKey("exams.id"), primary_key=True),
    db.Column("examiner_id", db.Integer, db.ForeignKey("users.id"), primary_key=True),
)


class Course(db.Model):
    __tablename__ = "courses"
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(30), unique=True, nullable=False)
    name = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text)
    credits = db.Column(db.Integer, default=0)
    status = db.Column(db.String(20), default="Active")  # Active / Inactive

    def to_dict(self):
        return dict(
            id=self.id,
            code=self.code,
            name=self.name,
            description=self.description,
            credits=self.credits,
            status=self.status,
            exam_count=len(self.exams),
        )


class Exam(db.Model):
    __tablename__ = "exams"
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey("courses.id"), nullable=False)
    name = db.Column(db.String(150), nullable=False)
    exam_type = db.Column(db.String(30), nullable=False)
    duration = db.Column(db.Integer, nullable=False)  # minutes
    max_marks = db.Column(db.Float, nullable=False)
    instructions = db.Column(db.Text)
    slot_start = db.Column(db.DateTime)
    slot_end = db.Column(db.DateTime)
    book_start = db.Column(db.DateTime)
    book_end = db.Column(db.DateTime)
    slot_creation_open = db.Column(db.Boolean, default=False)
    booking_open = db.Column(db.Boolean, default=False)
    status = db.Column(
        db.String(20), default="Draft"
    )  # Draft/Slot Creation/Booking Open/Closed/Completed
    results_published = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.now)

    course = db.relationship("Course", backref="exams")
    examiners = db.relationship("User", secondary=exam_examiners)
    rubrics = db.relationship(
        "Rubric", backref="exam", cascade="all, delete-orphan", order_by="Rubric.id"
    )
    slots = db.relationship("Slot", backref="exam", cascade="all, delete-orphan")

    @staticmethod
    def _in_window(start, end):
        now = datetime.now()
        return (start is None or now >= start) and (end is None or now <= end)

    def slot_window_open(self):
        return (
            bool(self.slot_creation_open)
            and self.status != "Completed"
            and self._in_window(self.slot_start, self.slot_end)
        )

    def booking_window_open(self):
        return (
            bool(self.booking_open)
            and self.status != "Completed"
            and self._in_window(self.book_start, self.book_end)
        )

    def sync_status(self):
        if self.status == "Completed":
            return
        if self.booking_open:
            self.status = "Booking Open"
        elif self.slot_creation_open:
            self.status = "Slot Creation"
        else:
            self.status = "Draft" if self.status == "Draft" else "Closed"

    def to_dict(self):
        return dict(
            id=self.id,
            course_id=self.course_id,
            course_code=self.course.code,
            course_name=self.course.name,
            name=self.name,
            exam_type=self.exam_type,
            duration=self.duration,
            max_marks=self.max_marks,
            instructions=self.instructions,
            slot_start=iso(self.slot_start),
            slot_end=iso(self.slot_end),
            book_start=iso(self.book_start),
            book_end=iso(self.book_end),
            slot_creation_open=self.slot_creation_open,
            booking_open=self.booking_open,
            slot_window_open=self.slot_window_open(),
            booking_window_open=self.booking_window_open(),
            status=self.status,
            results_published=self.results_published,
            examiners=[dict(id=e.id, name=e.name) for e in self.examiners],
            slot_count=len(self.slots),
            rubric_count=len(self.rubrics),
        )


class Rubric(db.Model):
    __tablename__ = "rubrics"
    id = db.Column(db.Integer, primary_key=True)
    exam_id = db.Column(db.Integer, db.ForeignKey("exams.id"), nullable=False)
    criterion = db.Column(db.String(150), nullable=False)
    max_marks = db.Column(db.Float, nullable=False)
    weightage = db.Column(db.Float, default=1.0)
    description = db.Column(db.Text)

    def to_dict(self):
        return dict(
            id=self.id,
            exam_id=self.exam_id,
            criterion=self.criterion,
            max_marks=self.max_marks,
            weightage=self.weightage,
            description=self.description,
        )
