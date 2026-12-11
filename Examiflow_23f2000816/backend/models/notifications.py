"""In-app notifications and CSV-export job records."""

from datetime import datetime
from extensions import db
from .common import iso


class Notification(db.Model):
    __tablename__ = "notifications"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    message = db.Column(db.String(400), nullable=False)
    read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.now)

    def to_dict(self):
        return dict(
            id=self.id, message=self.message, read=self.read, created_at=iso(self.created_at)
        )


class Export(db.Model):
    """User-triggered CSV export job record."""

    __tablename__ = "exports"
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    status = db.Column(db.String(20), default="Pending")  # Pending/Done/Failed
    filename = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=datetime.now)
    finished_at = db.Column(db.DateTime)

    def to_dict(self):
        return dict(
            id=self.id,
            status=self.status,
            filename=self.filename,
            created_at=iso(self.created_at),
            finished_at=iso(self.finished_at),
        )
