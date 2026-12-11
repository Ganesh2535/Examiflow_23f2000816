"""Examination slots and student bookings."""

from datetime import datetime
from extensions import db
from .common import ACTIVE, iso


class Slot(db.Model):
    __tablename__ = "slots"
    id = db.Column(db.Integer, primary_key=True)
    exam_id = db.Column(db.Integer, db.ForeignKey("exams.id"), nullable=False)
    examiner_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    date = db.Column(db.Date, nullable=False)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    capacity = db.Column(db.Integer, nullable=False, default=1)
    available = db.Column(db.Integer, nullable=False, default=1)
    status = db.Column(db.String(20), default="Available")  # Available/Full/Cancelled/Completed
    meeting_link = db.Column(db.String(300))

    examiner = db.relationship("User")
    bookings = db.relationship("Booking", backref="slot")

    def active_bookings(self):
        return [b for b in self.bookings if b.status in ACTIVE]

    def to_dict(self):
        return dict(
            id=self.id,
            exam_id=self.exam_id,
            exam_name=self.exam.name,
            course_code=self.exam.course.code,
            examiner_id=self.examiner_id,
            examiner_name=self.examiner.name,
            date=iso(self.date),
            start_time=self.start_time.strftime("%H:%M"),
            end_time=self.end_time.strftime("%H:%M"),
            capacity=self.capacity,
            available=self.available,
            booked=self.capacity - self.available,
            status=self.status,
            meeting_link=self.meeting_link,
        )


def refresh_slot(slot):
    """Recompute seats and Available/Full status from bookings."""
    active = sum(1 for b in Booking.query.filter_by(slot_id=slot.id).all() if b.status in ACTIVE)
    slot.available = max(slot.capacity - active, 0)
    if slot.status in ("Available", "Full"):
        slot.status = "Full" if slot.available == 0 else "Available"


class Booking(db.Model):
    __tablename__ = "bookings"
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    slot_id = db.Column(db.Integer, db.ForeignKey("slots.id"), nullable=False)
    exam_id = db.Column(db.Integer, db.ForeignKey("exams.id"), nullable=False)
    booking_date = db.Column(db.DateTime, default=datetime.now)
    status = db.Column(db.String(20), default="Booked")  # Booked/Cancelled/Completed
    rescheduled = db.Column(db.Boolean, default=False)

    student = db.relationship("User")
    exam = db.relationship("Exam")
    evaluation = db.relationship("Evaluation", backref="booking", uselist=False)

    def to_dict(self, with_eval=True):
        s = self.slot
        d = dict(
            id=self.id,
            student_id=self.student_id,
            student_name=self.student.name,
            student_email=self.student.email,
            roll_no=self.student.roll_no,
            slot_id=self.slot_id,
            exam_id=self.exam_id,
            exam_name=self.exam.name,
            course_code=self.exam.course.code,
            course_name=self.exam.course.name,
            date=iso(s.date),
            start_time=s.start_time.strftime("%H:%M"),
            end_time=s.end_time.strftime("%H:%M"),
            examiner_id=s.examiner_id,
            examiner_name=s.examiner.name,
            meeting_link=s.meeting_link,
            booking_date=iso(self.booking_date),
            status=self.status,
            rescheduled=self.rescheduled,
            max_marks=self.exam.max_marks,
        )
        if with_eval:
            ev = self.evaluation
            d["evaluation_status"] = ev.status if ev else "Pending"
            d["total_marks"] = ev.total_marks if ev and ev.status == "Submitted" else None
        return d
