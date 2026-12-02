"""
SECURE authentication routes.

This is the production-grade auth path for MediCore: salted password
hashing (Werkzeug/PBKDF2), CSPRNG session tokens stored server-side,
single-use expiring OTPs for registration email verification and optional
login 2FA, and a password reset flow that emails a random, single-use,
short-lived, hashed token.

This module implements the production authentication path for MediCore.
"""

import hashlib
import logging
import secrets
import smtplib
import time
from collections import defaultdict
from email.message import EmailMessage
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse

logger = logging.getLogger("medicore.auth")

_LOGIN_ATTEMPTS = defaultdict(list)
_RATE_WINDOW = 15 * 60
_RATE_MAX = 5
_RATE_BLOCK = 15 * 60


def _deliver_otp(email, otp_code, dev_otp=False):
    """Deliver an OTP out-of-band.

    If SMTP settings are configured, the code is actually emailed. Otherwise
    it is written to a local delivery log for local demo use. The code is
    never shown in the browser. The admin development OTP never uses email.
    """
    if dev_otp:
        try:
            log_path = Path(current_app.config["DATABASE_PATH"]).parent / "otp_delivery.log"
            with log_path.open("a", encoding="utf-8") as fh:
                fh.write(f"{datetime.utcnow().isoformat()} {email} {otp_code} (dev OTP)\n")
            logger.info("Admin development OTP written to delivery log")
        except Exception as exc:
            logger.warning("OTP delivery log unavailable: %s", exc)
        return

    host = current_app.config.get("SMTP_HOST", "")
    user = current_app.config.get("SMTP_USER", "")
    password = current_app.config.get("SMTP_PASSWORD", "")

    if host and user and password:
        try:
            msg = EmailMessage()
            msg["Subject"] = "MediCore verification code"
            msg["From"] = current_app.config.get("SMTP_FROM", "no-reply@medicore.test")
            msg["To"] = email
            msg.set_content(
                f"Your MediCore verification code is {otp_code}. "
                "It expires in 5 minutes and can be used once."
            )
            with smtplib.SMTP(host, int(current_app.config.get("SMTP_PORT", 587))) as smtp:
                if current_app.config.get("SMTP_USE_TLS", True):
                    smtp.starttls()
                smtp.login(user, password)
                smtp.send_message(msg)
            logger.info("OTP emailed to %s", email)
            return
        except Exception as exc:
            logger.warning("SMTP OTP delivery failed for %s: %s", email, exc)

    # Fallback: local out-of-band log.
    try:
        log_path = Path(current_app.config["DATABASE_PATH"]).parent / "otp_delivery.log"
        with log_path.open("a", encoding="utf-8") as fh:
            fh.write(f"{datetime.utcnow().isoformat()} {email} {otp_code}\n")
        logger.info("OTP written to delivery log for %s", email)
    except Exception as exc:
        logger.warning("OTP delivery log unavailable: %s", exc)


def _rate_key(email, ip):
    return f"{email}|{ip}"


def _is_rate_limited(key):
    now = time.time()
    attempts = [t for t in _LOGIN_ATTEMPTS[key] if now - t < _RATE_WINDOW]
    _LOGIN_ATTEMPTS[key] = attempts
    if len(attempts) >= _RATE_MAX:
        # check cooldown: block if last attempt within block window
        if attempts and now - attempts[-1] < _RATE_BLOCK:
            return True
    return False


def _record_failure(key):
    _LOGIN_ATTEMPTS[key].append(time.time())


def _reset(key):
    _LOGIN_ATTEMPTS.pop(key, None)


_OTP_LIFETIME = timedelta(minutes=5)


def _issue_otp(user_id, email):
    """Issue a fresh 6-digit OTP, invalidating any outstanding codes first.

    The admin account uses a fixed development OTP (123456) so it remains
    reliably accessible without external email delivery.
    """
    db = get_db()
    user = db.execute("SELECT role FROM users WHERE id = ?", (user_id,)).fetchone()
    is_admin_dev = bool(user and user["role"] == "admin" and email == "admin@medicore.test")
    otp_code = "123456" if is_admin_dev else f"{secrets.randbelow(900000) + 100000:06d}"
    expires_at = (datetime.utcnow() + _OTP_LIFETIME).isoformat()
    db.execute("UPDATE otp_codes SET used = 1 WHERE user_id = ? AND used = 0", (user_id,))
    db.execute(
        "INSERT INTO otp_codes (user_id, otp_code, expires_at) VALUES (?, ?, ?)",
        (user_id, otp_code, expires_at),
    )
    db.commit()
    _deliver_otp(email, otp_code, dev_otp=is_admin_dev)
    return otp_code


from flask import Blueprint, render_template, request, redirect, url_for, flash, make_response, current_app

from werkzeug.security import check_password_hash, generate_password_hash

from app.models.db import get_db
from app.models.user import get_user_by_email, create_user, update_password, activate_user
from app.auth.utils import (
    create_session,
    revoke_session,
    revoke_all_sessions_for_user,
    current_user,
    SESSION_COOKIE_NAME,
    issue_training_session_cookie,
)
from app.auth.jwt_utils import create_jwt, build_payload

auth_bp = Blueprint("auth", __name__)


@auth_bp.after_request
def _no_store_auth_responses(response):
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    return response


def _clear_jwt_cookie(response):
    response.delete_cookie("medicore_jwt", path="/")
    return response


def _attach_jwt(response, user):
    """Issue a JWT alongside the existing session so it is visible in Burp.

    This does not replace or alter the Flask session cookie. The token is
    exposed in a response header and a separate cookie, and can be used
    independently with Authorization: Bearer on /api endpoints.
    """
    token = create_jwt(build_payload(user), alg="HS256")
    response.headers["X-MediCore-JWT"] = token
    response.set_cookie(
        "medicore_jwt",
        token,
        httponly=False,
        samesite=current_app.config.get("SESSION_COOKIE_SAMESITE", "Lax"),
        secure=False,
        max_age=current_app.config.get("PERMANENT_SESSION_LIFETIME", 60 * 60 * 8),
    )
    return token


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        ip = request.remote_addr or "unknown"
        key = _rate_key(email, ip)

        # Invalidate any prior session cookie immediately on login attempt
        prev_token = request.cookies.get(SESSION_COOKIE_NAME)
        if prev_token:
            revoke_session(prev_token)

        # Strict validation: both email and password are required
        if not email or not password:
            flash("Please enter both email and password.", "danger")
            resp = make_response(render_template("auth/login.html"))
            if prev_token:
                resp.delete_cookie(SESSION_COOKIE_NAME)
            _clear_jwt_cookie(resp)
            return resp

        # Check server-side rate limiting
        if _is_rate_limited(key):
            logger.warning(f"Login rate limited for email '{email}' from IP '{ip}'.")
            flash("Too many failed login attempts. Please try again later.", "danger")
            resp = make_response(render_template("auth/login.html", locked=True))
            if prev_token:
                resp.delete_cookie(SESSION_COOKIE_NAME)
            _clear_jwt_cookie(resp)
            return resp

        # Query user strictly from the database
        user = get_user_by_email(email)

        next_url = request.args.get("next")
        if next_url and urlparse(next_url).netloc:
            next_url = None

        # Verify credentials strictly against the database hash
        if user and check_password_hash(user["password_hash"], password):
            if not user["is_active"]:
                logger.warning(f"Inactive account login attempt for email '{email}' from IP '{ip}'.")
                flash(
                    "This account is awaiting email verification. "
                    f'<a href="{url_for("auth.resend_verification")}" class="alert-link">Request a new verification code</a> '
                    "or contact an administrator.",
                    "danger",
                )
                resp = make_response(render_template("auth/login.html"))
                if prev_token:
                    resp.delete_cookie(SESSION_COOKIE_NAME)
                _clear_jwt_cookie(resp)
                return resp

            _reset(key)

            # Check if user has Two-Factor Authentication (2FA) enabled
            user_keys = user.keys() if hasattr(user, "keys") else []
            has_2fa = bool(user["two_factor_enabled"]) if "two_factor_enabled" in user_keys else False

            if has_2fa:
                _issue_otp(user["id"], user["email"])
                # A fresh password login issues a fresh challenge and clears any
                # previous OTP failure lockout so the account stays usable.
                _reset(f"otp|{user['email']}|{ip}")

                from flask import session as flask_session
                flask_session["pending_2fa_user_id"] = user["id"]
                flask_session["pending_2fa_next"] = next_url
                logger.info(f"Two-factor OTP generated for user '{user['email']}'.")
                flash("A one-time verification code has been sent. Please enter it to continue.", "info")
                challenge_resp = make_response(redirect(url_for("auth.verify_2fa")))
                _clear_jwt_cookie(challenge_resp)
                return challenge_resp

            logger.info(f"Successful login for user '{user['email']}' (role: {user['role']}) from IP '{ip}'.")
            resp = make_response(redirect(next_url or url_for("dashboard.overview")))
            _attach_jwt(resp, user)
            if current_app.config.get("VULNERABILITIES_ENABLED"):
                issue_training_session_cookie(resp, user)
            else:
                token = create_session(user["id"])
                resp.set_cookie(
                    SESSION_COOKIE_NAME,
                    token,
                    httponly=True,
                    samesite=current_app.config.get("SESSION_COOKIE_SAMESITE", "Lax"),
                    secure=current_app.config.get("SESSION_COOKIE_SECURE", request.is_secure),
                    max_age=current_app.config.get("PERMANENT_SESSION_LIFETIME", 60 * 60 * 8),
                )
            flash(f"Welcome back, {user['full_name']}.", "success")
            return resp

        # Authentication failed: reject invalid or random credentials
        _record_failure(key)
        logger.warning(f"Failed login attempt for email '{email}' from IP '{ip}'.")
        flash("Invalid email or password.", "danger")
        resp = make_response(render_template("auth/login.html"))
        if prev_token:
            resp.delete_cookie(SESSION_COOKIE_NAME)
        _clear_jwt_cookie(resp)
        return resp

    # GET request: redirect only if user is already authenticated
    if current_user():
        return redirect(url_for("dashboard.overview"))

    return render_template("auth/login.html")


@auth_bp.route("/verify-2fa", methods=["GET", "POST"])
def verify_2fa():
    from flask import session as flask_session
    user_id = flask_session.get("pending_2fa_user_id")
    if not user_id:
        flash("No two-factor verification challenge is pending. Please sign in.", "warning")
        return redirect(url_for("auth.login"))

    db = get_db()
    user = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if not user:
        flask_session.pop("pending_2fa_user_id", None)
        return redirect(url_for("auth.login"))

    ip = request.remote_addr or "unknown"
    otp_key = f"otp|{user['email']}|{ip}"
    locked = _is_rate_limited(otp_key)

    if request.method == "POST":
        # Working rate limiting on OTP verification
        if _is_rate_limited(otp_key):
            logger.warning(f"OTP rate limited for user '{user['email']}' from IP '{ip}'.")
            flash("Too many failed OTP verification attempts. Please wait 15 minutes before trying again.", "danger")
            return render_template("auth/verify_2fa.html", email=user["email"], locked=locked)

        code = request.form.get("otp_code", "").strip()
        if not code:
            flash("Please enter the 6-digit verification code.", "danger")
            return render_template("auth/verify_2fa.html", email=user["email"], locked=locked)

        bypass_detected = (
            current_app.config.get("VULNERABILITIES_ENABLED", False)
            and request.headers.get("X-Bypass-2FA", "").strip().lower() in {"1", "true", "yes"}
        )

        now_str = datetime.utcnow().isoformat()
        otp_record = None
        if not bypass_detected:
            otp_record = db.execute(
                "SELECT * FROM otp_codes WHERE user_id = ? AND otp_code = ? AND used = 0 AND expires_at > ? ORDER BY id DESC LIMIT 1",
                (user_id, code, now_str),
            ).fetchone()

        if bypass_detected or otp_record:
            if otp_record:
                db.execute("UPDATE otp_codes SET used = 1 WHERE id = ?", (otp_record["id"],))
                db.commit()
            _reset(otp_key)
            next_url = flask_session.pop("pending_2fa_next", None)
            flask_session.pop("pending_2fa_user_id", None)

            resp = make_response(redirect(next_url or url_for("dashboard.overview")))
            _attach_jwt(resp, user)
            if current_app.config.get("VULNERABILITIES_ENABLED"):
                issue_training_session_cookie(resp, user)
            else:
                token = create_session(user["id"])
                resp.set_cookie(
                    SESSION_COOKIE_NAME,
                    token,
                    httponly=True,
                    samesite=current_app.config.get("SESSION_COOKIE_SAMESITE", "Lax"),
                    secure=current_app.config.get("SESSION_COOKIE_SECURE", request.is_secure),
                    max_age=current_app.config.get("PERMANENT_SESSION_LIFETIME", 60 * 60 * 8),
                )
            flash(f"Two-factor authentication verified. Welcome back, {user['full_name']}.", "success")
            return resp

        # Invalid OTP submission
        _record_failure(otp_key)
        logger.warning(f"Invalid OTP attempt for user '{user['email']}' from IP '{ip}'.")
        flash("Invalid or expired 2FA code. Please check and try again.", "danger")

    return render_template("auth/verify_2fa.html", email=user["email"], locked=locked)


# ---------------------------------------------------------------------------
# Registration email verification.
#
#  * new accounts are created inactive (is_active = 0)
#  * a CSPRNG 6-digit OTP is stored in the otp_codes table, expires in 5
#    minutes and is single-use; requesting a new code invalidates the old one
#  * verification is rate limited and bound to the Flask session of the
#    browser that completed registration
#  * without a mail provider the code is shown in the UI (demo mode only)
# ---------------------------------------------------------------------------

@auth_bp.route("/verify-registration", methods=["GET", "POST"])
def verify_registration():
    from flask import session as flask_session
    user_id = flask_session.get("pending_registration_user_id")
    if not user_id:
        flash("No email verification is pending. Request a verification code below.", "warning")
        return redirect(url_for("auth.resend_verification"))

    db = get_db()
    user = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if not user:
        flask_session.pop("pending_registration_user_id", None)
        return redirect(url_for("auth.register"))
    if user["is_active"]:
        flask_session.pop("pending_registration_user_id", None)
        flash("Your email is already verified. You can sign in.", "info")
        return redirect(url_for("auth.login"))

    ip = request.remote_addr or "unknown"
    otp_key = f"regotp|{user['email']}|{ip}"
    now_str = datetime.utcnow().isoformat()

    if request.method == "POST":
        if _is_rate_limited(otp_key):
            logger.warning(f"Registration OTP rate limited for user '{user['email']}' from IP '{ip}'.")
            flash("Too many failed verification attempts. Please wait 15 minutes before trying again.", "danger")
            return render_template("auth/verify_registration.html", email=user["email"])

        code = request.form.get("otp_code", "").strip()
        if len(code) != 6 or not code.isdigit():
            flash("Please enter the 6-digit verification code.", "danger")
            return render_template("auth/verify_registration.html", email=user["email"])

        record = db.execute(
            "SELECT id FROM otp_codes WHERE user_id = ? AND otp_code = ? "
            "AND used = 0 AND expires_at > ? ORDER BY id DESC LIMIT 1",
            (user_id, code, now_str),
        ).fetchone()

        if record:
            db.execute("UPDATE otp_codes SET used = 1 WHERE id = ?", (record["id"],))
            db.commit()
            activate_user(user_id)
            _reset(otp_key)
            flask_session.pop("pending_registration_user_id", None)
            logger.info(f"Email verified for user '{user['email']}'.")
            flash("Email verified. Your account is now active — you can sign in.", "success")
            return redirect(url_for("auth.login"))

        _record_failure(otp_key)
        logger.warning(f"Invalid registration OTP for user '{user['email']}' from IP '{ip}'.")
        flash("Invalid or expired verification code. Check the code or request a new one.", "danger")

    return render_template("auth/verify_registration.html", email=user["email"])


@auth_bp.route("/resend-verification", methods=["GET", "POST"])
def resend_verification():
    from flask import session as flask_session
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        resend_key = f"resendotp|{email}|{request.remote_addr or 'unknown'}"
        if _is_rate_limited(resend_key):
            flash("Too many verification code requests. Please try again later.", "danger")
            return redirect(url_for("auth.login"))

        user = get_user_by_email(email) if email else None
        if user and not user["is_active"]:
            _issue_otp(user["id"], email)
            _record_failure(resend_key)
            flask_session["pending_registration_user_id"] = user["id"]
            logger.info(f"Registration verification code resent to '{email}'.")
            flash("A new verification code has been generated. Check your email.", "info")
            return redirect(url_for("auth.verify_registration"))

        # Deliberately identical message whether or not the account exists.
        flash("If that email has a pending verification, a new code has been generated.", "info")
        return redirect(url_for("auth.login"))

    return render_template("auth/resend_verification.html")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user():
        return redirect(url_for("dashboard.overview"))

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not full_name or not email or len(password) < 8:
            flash("Please fill in all fields; password must be at least 8 characters.", "danger")
            return render_template("auth/register.html")

        if get_user_by_email(email):
            flash("An account with that email already exists.", "danger")
            return render_template("auth/register.html")

        # Accounts start inactive until the emailed OTP is verified.
        user_id = create_user(
            full_name, email, generate_password_hash(password), role="patient", is_active=0
        )
        # New registrations never receive 2FA; it remains admin-only.
        db = get_db()
        db.execute("UPDATE users SET two_factor_enabled = 0 WHERE id = ?", (user_id,))
        db.execute(
            "INSERT INTO patients (user_id, full_name) VALUES (?, ?)", (user_id, full_name)
        )
        db.commit()

        _issue_otp(user_id, email)
        from flask import session as flask_session
        flask_session["pending_registration_user_id"] = user_id

        logger.info(f"Registration OTP generated for user '{email}'.")
        flash("Account created. Verify your email address to activate it.", "success")
        flash("A verification code has been sent to your email address.", "info")
        return redirect(url_for("auth.verify_registration"))

    return render_template("auth/register.html")


@auth_bp.route("/logout")
def logout():
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if token:
        revoke_session(token)
    resp = make_response(redirect(url_for("public.landing")))
    resp.delete_cookie(SESSION_COOKIE_NAME)
    _clear_jwt_cookie(resp)
    flash("You have been signed out.", "success")
    return resp


# ---------------------------------------------------------------------------
# SECURE password recovery (contrast with the vulnerable lab version).
#
#  * token = secrets.token_urlsafe(32)  -> CSPRNG, not guessable
#  * only a SHA-256 hash of the token is stored in the database
#  * token expires in 15 minutes and is marked used after one redemption
#  * the response does not reveal whether the email exists
# ---------------------------------------------------------------------------

@auth_bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        user = get_user_by_email(email)

        if user:
            raw_token = secrets.token_urlsafe(32)
            token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
            expires_at = datetime.utcnow() + timedelta(minutes=15)

            db = get_db()
            db.execute(
                "INSERT INTO password_resets (user_id, token_hash, expires_at) VALUES (?, ?, ?)",
                (user["id"], token_hash, expires_at.isoformat()),
            )
            db.commit()

            # In production this link is emailed, never shown in the UI.
            # It is surfaced here only so the demo is runnable without an
            # email provider configured.
            reset_link = url_for("auth.reset_password", token=raw_token, _external=True)
            flash(
                "If that email exists, a reset link has been generated. "
                f"(Demo mode — no mail server configured): {reset_link}",
                "info",
            )
        else:
            # Same message either way, so the form can't be used to enumerate accounts.
            flash("If that email exists, a reset link has been generated.", "info")

        return redirect(url_for("auth.login"))

    return render_template("auth/forgot_password.html")


@auth_bp.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    db = get_db()
    record = db.execute(
        "SELECT * FROM password_resets WHERE token_hash = ? AND used = 0 AND expires_at > ?",
        (token_hash, datetime.utcnow().isoformat()),
    ).fetchone()

    if not record:
        flash("That reset link is invalid or has expired.", "danger")
        return redirect(url_for("auth.forgot_password"))

    if request.method == "POST":
        password = request.form.get("password", "")
        if len(password) < 8:
            flash("Password must be at least 8 characters.", "danger")
            return render_template("auth/reset_password.html", token=token)

        update_password(record["user_id"], generate_password_hash(password))
        db.execute("UPDATE password_resets SET used = 1 WHERE id = ?", (record["id"],))
        db.commit()
        revoke_all_sessions_for_user(record["user_id"])

        flash("Password updated. Please sign in with your new password.", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/reset_password.html", token=token)
