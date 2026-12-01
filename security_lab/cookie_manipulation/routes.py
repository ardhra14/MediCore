"""
Isolated Cookie Manipulation Security Lab.

Demonstrates CWE-345 (Insufficient Verification of Data Authenticity) and
CWE-287 (Improper Authentication): an application that trusts an unsigned,
client-controlled JSON cookie for authentication and authorization, allowing
role escalation (user -> admin) simply by editing the cookie.

DANGER: This lab is INTENTIONALLY VULNERABLE.
- It is gated behind SECURITY_LAB_ENABLED=1 and is never registered otherwise.
- A before_request hook rejects any Host other than 127.0.0.1 / localhost.
- It uses its own dummy accounts (student / admin) and never touches real
  MediCore accounts, sessions, or patient data.
- It is isolated from the production authentication system in app/auth/.

Deliberately vulnerable code is explicitly marked below. Do not copy these
patterns into production.
"""

import json
import logging

from flask import (
    Blueprint,
    abort,
    flash,
    make_response,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

logger = logging.getLogger("medicore.security_lab.cookie_manipulation")

cookie_manipulation_bp = Blueprint(
    "cookie_manipulation",
    __name__,
    url_prefix="/lab/cookie-manipulation",
)

VULNERABLE_MODE = "vulnerable"
SECURE_MODE = "secure"

# Cookie used only by the VULNERABLE mode. It carries a plaintext JSON blob
# that the application trusts without any integrity check.
LAB_COOKIE_NAME = "lab_auth_cookie"
# Flask signed-session key used only by the SECURE mode.
LAB_SESSION_USER_KEY = "lab_user"


# ---------------------------------------------------------------------------
# Isolated dummy account store (NOT the real MediCore users table).
# These accounts exist ONLY inside this lab and are never shared with
# production authentication.
# ---------------------------------------------------------------------------
LAB_ACCOUNTS = {
    "student": {
        "password": "student123",
        "user_id": 1,
        "role": "user",
        "full_name": "Student User",
    },
    "admin": {
        "password": "admin123",
        "user_id": 2,
        "role": "admin",
        "full_name": "Lab Administrator",
    },
}


def _mode():
    """Read the requested demonstration mode (?mode= or ?form field mode=)."""
    return (
        request.args.get("mode")
        or request.form.get("mode")
        or VULNERABLE_MODE
    )


def _is_secure_mode():
    return _mode() == SECURE_MODE


def _dummy_user(username):
    """Look up a dummy lab account by username. Returns None if unknown."""
    acct = LAB_ACCOUNTS.get(username)
    if not acct:
        return None
    return {
        "username": username,
        "user_id": acct["user_id"],
        "role": acct["role"],
        "full_name": acct["full_name"],
    }


@cookie_manipulation_bp.before_request
def _restrict_to_localhost():
    """Lab safety guardrail: refuse any request not originating from localhost."""
    host = (request.host or "").split(":", 1)[0]
    if host not in {"127.0.0.1", "localhost"}:
        abort(403)


def _csrf_token_valid():
    """Lightweight CSRF check for state-changing lab forms.

    Mirrors the production pattern (a token bound to the Flask session) but
    stays optional so the lab remains runnable when WTF_CSRF_ENABLED=0, as
    in the automated test suite.
    """
    from flask import current_app

    if not current_app.config.get("WTF_CSRF_ENABLED", True):
        return True
    token = request.form.get("csrf_token", "")
    expected = session.get("_csrf_token")
    return bool(token) and bool(expected) and token == expected


# ---------------------------------------------------------------------------
# VULNERABLE mode: client-trusted, unsigned JSON cookie
# ---------------------------------------------------------------------------
def _issue_vulnerable_cookie(response, user):
    """Deliberately vulnerable: writes a plaintext, UNSIGNED JSON blob to a
    client-controlled cookie. The application later trusts this blob for
    authentication AND authorization with no signature, HMAC, or server-side
    verification.

    MARKED DELIBERATELY VULNERABLE - do not copy this pattern to production.
    """
    payload = {
        "username": user["username"],
        "user_id": user["user_id"],
        "role": user["role"],
        "authenticated": True,
    }
    cookie_value = json.dumps(payload, separators=(",", ":"))
    # No HttpOnly (readable/editable by client-side JS), no signature, no
    # SameSite restrictions needed for the demo, max_age 8 hours.
    response.set_cookie(
        LAB_COOKIE_NAME,
        cookie_value,
        httponly=False,
        samesite="Lax",
        secure=False,
        max_age=60 * 60 * 8,
    )
    return cookie_value


def _clear_vulnerable_cookie(response):
    response.delete_cookie(LAB_COOKIE_NAME)
    return response


def _read_vulnerable_cookie():
    """Return (parsed_dict, raw_string) from the client cookie, or (None, raw)."""
    raw = request.cookies.get(LAB_COOKIE_NAME)
    if not raw:
        return None, None
    try:
        data = json.loads(raw)
    except (ValueError, TypeError):
        return None, raw
    return data, raw


def _vulnerable_auth_context():
    """Build the auth context trusted ENTIRELY from the client cookie.

    No integrity check is performed: whatever the cookie says is accepted.
    This is the core flaw being demonstrated.
    """
    data, raw = _read_vulnerable_cookie()
    authenticated = bool(data and data.get("authenticated") is True)
    username = data.get("username") if isinstance(data, dict) else None
    role = data.get("role") if isinstance(data, dict) else None
    user_id = data.get("user_id") if isinstance(data, dict) else None
    can_access_admin = authenticated and role == "admin"
    return {
        "authenticated": authenticated,
        "username": username,
        "user_id": user_id,
        "role": role,
        "cookie_raw": raw,
        "cookie_decoded": data,
        "can_access_admin": can_access_admin,
        "source": "client cookie (unsigned, trusted without verification)",
    }


# ---------------------------------------------------------------------------
# SECURE mode: Flask signed session, role controlled server-side
# ---------------------------------------------------------------------------
def _secure_auth_context():
    """Build the auth context from Flask's cryptographically signed session.

    The role is read from the server-side dummy account store at login time
    and re-validated on every request. Tampering with the signed session
    cookie causes Flask to reject it, so the client cannot escalate its role.
    """
    user = session.get(LAB_SESSION_USER_KEY)
    if not user:
        return {
            "authenticated": False,
            "username": None,
            "user_id": None,
            "role": None,
            "cookie_raw": None,
            "cookie_decoded": None,
            "can_access_admin": False,
            "source": "signed server session (role verified server-side)",
        }
    role = user.get("role")
    return {
        "authenticated": True,
        "username": user.get("username"),
        "user_id": user.get("user_id"),
        "role": role,
        "cookie_raw": None,  # signed session value is not exposed as plaintext
        "cookie_decoded": None,
        "can_access_admin": bool(role == "admin"),
        "source": "signed server session (role verified server-side)",
    }


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
@cookie_manipulation_bp.route("/")
def index():
    """Lab landing page: explains the exercise, lists dummy accounts, and lets
    the visitor switch between vulnerable and secure demonstration modes."""
    return render_template(
        "lab_cookie_index.html",
        mode=_mode(),
        vulnerable=not _is_secure_mode(),
    )


@cookie_manipulation_bp.route("/login", methods=["GET", "POST"])
def login():
    """Lab login page. Issues either the vulnerable plaintext cookie or the
    secure signed session, depending on the active mode."""
    mode = _mode()
    if request.method == "POST":
        if not _csrf_token_valid():
            flash("CSRF token missing or invalid. Please refresh and try again.", "danger")
            return (
                render_template(
                    "lab_cookie_login.html",
                    mode=mode,
                    vulnerable=not _is_secure_mode(),
                ),
                400,
            )

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        acct = LAB_ACCOUNTS.get(username)
        if not acct or acct["password"] != password:
            logger.warning("Failed lab login attempt for username '%s'.", username)
            flash("Invalid lab username or password.", "danger")
            return render_template(
                "lab_cookie_login.html",
                mode=mode,
                vulnerable=not _is_secure_mode(),
            )
        user = {
            "username": username,
            "user_id": acct["user_id"],
            "role": acct["role"],
            "full_name": acct["full_name"],
        }

        if _is_secure_mode():
            # SECURE: clear any prior session, store only a server-trusted
            # reference in Flask's signed session. Role comes from our dummy
            # store, never from the client.
            session.clear()
            session[LAB_SESSION_USER_KEY] = {
                "username": user["username"],
                "user_id": user["user_id"],
                "role": user["role"],
            }
            session.permanent = True
            flash(
                f"Signed in securely as {user['full_name']} (role: {user['role']}). "
                "Authorization is server-controlled; the cookie is signed.",
                "success",
            )
            return redirect(url_for("cookie_manipulation.dashboard", mode=SECURE_MODE))

        # VULNERABLE: issue the plaintext unsigned JSON cookie carrying role.
        # The client is free to edit it; the server will trust whatever it says.
        resp = make_response(
            redirect(url_for("cookie_manipulation.dashboard", mode=VULNERABLE_MODE))
        )
        cookie_value = _issue_vulnerable_cookie(resp, user)
        flash(
            f"Vulnerable lab login: cookie issued for {user['full_name']} "
            f"(role: {user['role']}). The cookie is unsigned and client-editable.",
            "warning",
        )
        logger.warning(
            "VULN cookie auth issued for %s (role=%s) — server trusts unsigned client cookie",
            username,
            user["role"],
        )
        return resp

    return render_template(
        "lab_cookie_login.html",
        mode=mode,
        vulnerable=not _is_secure_mode(),
    )


@cookie_manipulation_bp.route("/dashboard")
def dashboard():
    """Shows the current authentication/authorization state and whether the
    simulated admin page is reachable. In vulnerable mode it also offers a
    cookie editor so the student can reproduce the role-escalation exploit."""
    mode = _mode()
    ctx = _secure_auth_context() if _is_secure_mode() else _vulnerable_auth_context()
    return render_template(
        "lab_cookie_dashboard.html",
        mode=mode,
        vulnerable=not _is_secure_mode(),
        **ctx,
    )


@cookie_manipulation_bp.route("/cookie/edit", methods=["POST"])
def cookie_edit():
    """Demo helper that re-issues the vulnerable cookie with attacker-controlled
    fields (role, user_id, authenticated). Only available in vulnerable mode.

    This automates what an attacker would otherwise do with Browser DevTools
    or Burp Suite: edit the cookie and resubmit it to the application.
    """
    mode = _mode()
    if _is_secure_mode():
        flash(
            "Cookie editing is disabled in secure mode: signed sessions reject "
            "tampered authentication data.",
            "info",
        )
        return redirect(url_for("cookie_manipulation.dashboard", mode=SECURE_MODE))

    if not _csrf_token_valid():
        flash("CSRF token missing or invalid.", "danger")
        return redirect(url_for("cookie_manipulation.dashboard", mode=VULNERABLE_MODE))

    username = request.form.get("username", "student").strip() or "student"
    role = request.form.get("role", "user") or "user"
    try:
        user_id = int(request.form.get("user_id", "1"))
    except ValueError:
        user_id = 1
    authenticated = request.form.get("authenticated", "true").lower() in {
        "true",
        "1",
        "yes",
        "on",
    }

    # NOTE: we intentionally do NOT look this user up in LAB_ACCOUNTS. We
    # trust whatever the client submitted — the exact flaw under study.
    user = {"username": username, "user_id": user_id, "role": role}

    resp = make_response(
        redirect(url_for("cookie_manipulation.dashboard", mode=VULNERABLE_MODE))
    )
    cookie_value = _issue_vulnerable_cookie(resp, user)
    flash(
        f"Vulnerable cookie re-issued: role set to '{role}' "
        f"(authenticated={authenticated}). No integrity check was performed.",
        "danger",
    )
    logger.warning(
        "VULN cookie tampered: username=%s user_id=%s role=%s (client-controlled)",
        username,
        user_id,
        role,
    )
    return resp


@cookie_manipulation_bp.route("/admin")
def admin():
    """Simulated admin console. Grants access only if the (mode-dependent)
    authorization decision says the current principal is an admin.

    In vulnerable mode the decision comes from the client cookie.
    In secure mode it comes from the server-trusted signed session.
    """
    mode = _mode()
    ctx = _secure_auth_context() if _is_secure_mode() else _vulnerable_auth_context()

    if not ctx["authenticated"]:
        flash("Please sign in to access the simulated admin console.", "warning")
        return redirect(url_for("cookie_manipulation.login", mode=mode))

    if not ctx["can_access_admin"]:
        flash(
            f"Access denied (HTTP 403): your role is '{ctx['role'] or 'none'}', "
            "not admin. Role escalation required.",
            "danger",
        )
        return redirect(url_for("cookie_manipulation.dashboard", mode=mode))

    # Dummy administrative data ONLY — no real patient records or production
    # functions are ever exposed from this lab.
    admin_data = {
        "title": "Simulated Admin Console (Security Lab)",
        "notices": [
            "Simulated system health: OK",
            "Simulated lab accounts: student (user), admin (admin)",
            "No real patient records or production functions are exposed here.",
        ],
    }
    return render_template(
        "lab_cookie_admin.html",
        mode=mode,
        vulnerable=not _is_secure_mode(),
        ctx=ctx,
        admin_data=admin_data,
    )


@cookie_manipulation_bp.route("/logout")
def logout():
    """Invalidates the lab session / clears the lab cookie."""
    mode = _mode()
    if _is_secure_mode():
        session.clear()
        flash("Secure lab session invalidated and cleared.", "info")
        return redirect(url_for("cookie_manipulation.index", mode=SECURE_MODE))

    resp = make_response(
        redirect(url_for("cookie_manipulation.index", mode=VULNERABLE_MODE))
    )
    _clear_vulnerable_cookie(resp)
    flash("Vulnerable lab cookie cleared.", "info")
    return resp
