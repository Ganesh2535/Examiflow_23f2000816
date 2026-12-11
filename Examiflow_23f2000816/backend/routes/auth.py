"""Student registration, login and profile endpoints."""

import re
from flask import Blueprint, g
from models import User
from extensions import db
from utils import ok, ApiError, body, make_token, auth_required

bp = Blueprint("auth", __name__, url_prefix="/api/auth")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _check_password(pw):
    if not pw or len(pw) < 6:
        raise ApiError("Password must be at least 6 characters")


@bp.post("/register")
def register():
    d = body()
    name, email = (d.get("name") or "").strip(), (d.get("email") or "").strip().lower()
    if not name:
        raise ApiError("Name is required")
    if not EMAIL_RE.match(email):
        raise ApiError("A valid email is required")
    _check_password(d.get("password"))
    if User.query.filter_by(email=email).first():
        raise ApiError("Email already registered", 409)
    u = User(
        name=name,
        email=email,
        role="student",
        phone=d.get("phone"),
        roll_no=(d.get("roll_no") or "").strip() or None,
    )
    u.set_password(d["password"])
    db.session.add(u)
    db.session.commit()
    return ok({"token": make_token(u), "user": u.to_dict()}, "Registration successful", 201)


@bp.post("/login")
def login():
    d = body()
    u = User.query.filter_by(email=(d.get("email") or "").strip().lower()).first()
    if not u or not u.check_password(d.get("password") or ""):
        raise ApiError("Invalid email or password", 401)
    if not u.active:
        raise ApiError("Your account has been deactivated", 403)
    return ok({"token": make_token(u), "user": u.to_dict()}, "Login successful")


@bp.get("/me")
@auth_required()
def me():
    return ok(g.user.to_dict())


@bp.put("/me")
@auth_required()
def update_me():
    d, u = body(), g.user
    name = (d.get("name") or "").strip()
    if not name:
        raise ApiError("Name is required")
    u.name, u.phone = name, d.get("phone")
    if u.role == "student":
        u.roll_no = (d.get("roll_no") or "").strip() or None
    if u.role == "examiner":
        u.department = d.get("department")
    if d.get("new_password"):
        if not u.check_password(d.get("current_password") or ""):
            raise ApiError("Current password is incorrect")
        _check_password(d["new_password"])
        u.set_password(d["new_password"])
    db.session.commit()
    return ok(u.to_dict(), "Profile updated")
