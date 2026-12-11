"""Helpers used by every route: JSON replies, JWT login tokens, role checks, validation and caching."""

from datetime import datetime
from functools import wraps
from flask import jsonify, request, g, current_app
import base64
import hashlib
import hmac
import json
import time
from extensions import db, cache
from models import User, Notification


class ApiError(Exception):
    def __init__(self, message, code=400):
        super().__init__(message)
        self.message, self.code = message, code


def ok(data=None, message=None, code=200):
    return jsonify({"data": data, "message": message}), code


def err(message, code=400):
    return jsonify({"error": message}), code


class TokenError(Exception):
    pass


class TokenExpired(TokenError):
    pass


def _b64(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _unb64(text):
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _sign(signing_input):
    key = current_app.config["SECRET_KEY"].encode()
    return hmac.new(key, signing_input.encode(), hashlib.sha256).digest()


def _encode_part(data):
    """Turn a dict into one base64 piece of the token."""
    return _b64(json.dumps(data, separators=(",", ":")).encode())


def make_token(user):
    """JSON Web Token (HS256): header.payload.signature, with an expiry claim."""
    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": str(user.id),
        "role": user.role,
        "iat": now,
        "exp": now + current_app.config["TOKEN_MAX_AGE"],
    }
    signing_input = _encode_part(header) + "." + _encode_part(payload)
    return signing_input + "." + _b64(_sign(signing_input))


def decode_token(token):
    try:
        head, body_, sig = token.split(".")
        if json.loads(_unb64(head)).get("alg") != "HS256":
            raise TokenError("unsupported algorithm")
        if not hmac.compare_digest(_unb64(sig), _sign(head + "." + body_)):
            raise TokenError("bad signature")
        payload = json.loads(_unb64(body_))
    except TokenError:
        raise
    except Exception:
        raise TokenError("malformed token")
    if payload.get("exp", 0) < time.time():
        raise TokenExpired("expired")
    return payload


def auth_required(*roles):
    def deco(fn):
        @wraps(fn)
        def wrapper(*a, **kw):
            h = request.headers.get("Authorization", "")
            if not h.startswith("Bearer "):
                return err("Authentication required", 401)
            try:
                data = decode_token(h[7:])
            except TokenExpired:
                return err("Session expired, please log in again", 401)
            except TokenError:
                return err("Invalid token", 401)
            user = db.session.get(User, int(data["sub"]))
            if not user or not user.active:
                return err("Account missing or deactivated", 401)
            if roles and user.role not in roles:
                return err("You do not have access to this resource", 403)
            g.user = user
            return fn(*a, **kw)

        return wrapper

    return deco


def body():
    return request.get_json(silent=True) or {}


def get_or_404(model, id_, label=None):
    obj = db.session.get(model, id_)
    if not obj:
        raise ApiError(f"{label or model.__name__} not found", 404)
    return obj


def parse_dt(v, label="Date"):
    if v in (None, ""):
        return None
    try:
        return datetime.fromisoformat(str(v))
    except ValueError:
        raise ApiError(f"{label} is not a valid date/time")


def to_num(v, label, minimum=None, maximum=None, integer=False):
    try:
        n = int(v) if integer else float(v)
    except (TypeError, ValueError):
        raise ApiError(f"{label} must be a number")
    if minimum is not None and n < minimum:
        raise ApiError(f"{label} must be at least {minimum}")
    if maximum is not None and n > maximum:
        raise ApiError(f"{label} must be at most {maximum}")
    return n


def notify(user_id, message):
    db.session.add(Notification(user_id=user_id, message=message[:400]))


def cached(key, builder, ttl=None):
    hit = cache.get(key)
    if hit is not None:
        g.cache_status = "HIT"
        return hit
    val = builder()
    cache.set(key, val, ttl)
    g.cache_status = "MISS"
    return val
