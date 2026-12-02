"""
Authentication helpers for MediCore.

In local training mode a deliberately weak, client-controlled session cookie is
used so that cookie manipulation can be demonstrated against the real patient
portal. In production/secure mode high-entropy server-side sessions are used.
"""
import json
import secrets
from urllib.parse import quote, unquote
from datetime import datetime, timedelta
from functools import wraps

from flask import current_app, g, redirect, request, session, url_for, flash

from app.models.db import get_db
from app.models.user import get_user_by_id


SESSION_COOKIE_NAME = "medicore_session"


def _vulnerabilities_enabled():
    return bool(current_app.config.get("VULNERABILITIES_ENABLED", False))


def generate_secure_session_id():
    return secrets.token_urlsafe(32)


def create_session(user_id):
    db = get_db()
    token = generate_secure_session_id()
    expires_at = datetime.utcnow() + timedelta(
        seconds=current_app.config["PERMANENT_SESSION_LIFETIME"]
    )
    db.execute(
        "INSERT INTO sessions (id, user_id, expires_at) VALUES (?, ?, ?)",
        (token, user_id, expires_at.isoformat()),
    )
    db.commit()
    return token


def revoke_session(token):
    db = get_db()
    db.execute("UPDATE sessions SET revoked = 1 WHERE id = ?", (token,))
    db.commit()


def revoke_all_sessions_for_user(user_id):
    db = get_db()
    db.execute("UPDATE sessions SET revoked = 1 WHERE user_id = ?", (user_id,))
    db.commit()


def get_session_user(token):
    if not token:
        return None
    db = get_db()
    row = db.execute(
        "SELECT u.*, s.id AS session_token, s.expires_at AS session_expires_at "
        "FROM sessions s JOIN users u ON u.id = s.user_id "
        "WHERE s.id = ? AND s.revoked = 0 AND s.expires_at > ? AND u.is_active = 1",
        (token, datetime.utcnow().isoformat()),
    ).fetchone()
    return row


# ---------------------------------------------------------------------------
# Deliberately weak training-mode session cookie (VULNERABILITY: cookie
# manipulation). The cookie carries readable JSON with user_id/role and is
# trusted by the server without integrity verification.
# ---------------------------------------------------------------------------
def issue_training_session_cookie(response, user):
    payload = {
        "user_id": user["id"],
        "email": user["email"],
        "full_name": user["full_name"],
        "role": user["role"],
        "authenticated": True,
    }
    # URL-encode the JSON so browsers store a clean cookie value without
    # quoting/escaping issues, while remaining readable after decoding.
    cookie_value = quote(json.dumps(payload, separators=(",", ":")))
    response.set_cookie(
        SESSION_COOKIE_NAME,
        cookie_value,
        httponly=False,
        samesite=current_app.config.get("SESSION_COOKIE_SAMESITE", "Lax"),
        secure=False,
        max_age=current_app.config.get("PERMANENT_SESSION_LIFETIME", 60 * 60 * 8),
    )
    return cookie_value


def get_training_session_user():
    raw = request.cookies.get(SESSION_COOKIE_NAME)
    if not raw:
        return None
    try:
        data = json.loads(unquote(raw))
    except (ValueError, TypeError):
        return None
    if not isinstance(data, dict):
        return None

    # Deliberately weak: any cookie carrying a user id (or email) is trusted.
    user_id = data.get("user_id") or data.get("id")
    email = data.get("email")

    if not user_id and email:
        from app.models.user import get_user_by_email
        user = get_user_by_email(str(email).strip().lower())
    else:
        try:
            user_id = int(user_id)
        except (TypeError, ValueError):
            return None
        user = get_user_by_id(user_id)

    if not user or not user["is_active"]:
        return None
    return user


def current_user():
    if "user" in g:
        return g.user
    if _vulnerabilities_enabled():
        user = get_training_session_user()
        if user is not None:
            g.user = user
            return g.user
    token = request.cookies.get(SESSION_COOKIE_NAME)
    g.user = get_session_user(token) if token else None
    return g.user


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user():
            flash("Please sign in to continue.", "warning")
            return redirect(url_for("auth.login", next=request.path))
        return view(*args, **kwargs)

    return wrapped


def roles_required(*roles):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            user = current_user()
            if not user:
                flash("Please sign in to continue.", "warning")
                return redirect(url_for("auth.login", next=request.path))
            if user["role"] not in roles:
                flash("You do not have permission to view that page.", "danger")
                return redirect(url_for("dashboard.overview"))
            return view(*args, **kwargs)

        return wrapped

    return decorator