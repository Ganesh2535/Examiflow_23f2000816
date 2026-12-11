"""Evaluations, rubric scores and the weighted-total calculation."""

from datetime import datetime
from extensions import db
from .common import iso


class Evaluation(db.Model):
    __tablename__ = "evaluations"
    id = db.Column(db.Integer, primary_key=True)
    booking_id = db.Column(db.Integer, db.ForeignKey("bookings.id"), unique=True, nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    examiner_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    total_marks = db.Column(db.Float, default=0)
    remarks = db.Column(db.Text)
    evaluation_date = db.Column(db.DateTime, default=datetime.now)
    status = db.Column(db.String(20), default="Draft")  # Draft / Submitted

    scores = db.relationship("EvaluationScore", backref="evaluation", cascade="all, delete-orphan")

    def to_dict(self):
        return dict(
            id=self.id,
            booking_id=self.booking_id,
            student_id=self.student_id,
            examiner_id=self.examiner_id,
            total_marks=self.total_marks,
            remarks=self.remarks,
            evaluation_date=iso(self.evaluation_date),
            status=self.status,
            scores=[
                dict(
                    rubric_id=s.rubric_id,
                    criterion=s.rubric.criterion,
                    marks=s.marks,
                    max_marks=s.rubric.max_marks,
                    weightage=s.rubric.weightage,
                )
                for s in self.scores
            ],
        )


class EvaluationScore(db.Model):
    __tablename__ = "evaluation_scores"
    id = db.Column(db.Integer, primary_key=True)
    evaluation_id = db.Column(db.Integer, db.ForeignKey("evaluations.id"), nullable=False)
    rubric_id = db.Column(db.Integer, db.ForeignKey("rubrics.id"), nullable=False)
    marks = db.Column(db.Float, nullable=False, default=0)
    rubric = db.relationship("Rubric")


def compute_total(evaluation, exam):
    """Weighted total scaled to the exam's max marks."""
    tw = sum((s.rubric.weightage or 0) for s in evaluation.scores) or 0
    if tw <= 0:
        return round(sum(s.marks for s in evaluation.scores), 2)
    frac = (
        sum(
            (s.marks / s.rubric.max_marks) * (s.rubric.weightage or 0)
            for s in evaluation.scores
            if s.rubric.max_marks
        )
        / tw
    )
    return round(frac * exam.max_marks, 2)
