"""Unified user model (admin / examiner / student)."""

from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from extensions import db
from .common import iso


class User(db.Model):
    """Unified user model: role in {admin, examiner, student}."""

    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, index=True)
    phone = db.Column(db.String(30))
    department = db.Column(db.String(120))  # examiners
    roll_no = db.Column(db.String(50))  # students
    active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.now)

    def set_password(self, pw):
        self.password_hash = generate_password_hash(pw)

    def check_password(self, pw):
        return check_password_hash(self.password_hash, pw)

    def to_dict(self):
        return dict(
            id=self.id,
            name=self.name,
            email=self.email,
            role=self.role,
            phone=self.phone,
            department=self.department,
            roll_no=self.roll_no,
            active=self.active,
            status="Active" if self.active else "Inactive",
            created_at=iso(self.created_at),
        )
