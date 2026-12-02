import time

from flask import Blueprint, request, jsonify
from werkzeug.security import check_password_hash

from app.models.db import get_db
from app.models.user import get_user_by_email
from app.auth.jwt_utils import create_jwt, verify_jwt

account_api_bp = Blueprint("account_api", __name__, url_prefix="/api")


def _extract_token():
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        return auth[7:].strip()
    return request.args.get("token") or request.cookies.get("medicore_jwt") or ""


@account_api_bp.route("/auth/token", methods=["POST"])
def issue_token():
    data = request.get_json(silent=True) or {}
    if not data:
        data = request.form
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    if not email or not password:
        return jsonify({"error": "Email and password are required"}), 400
    user = get_user_by_email(email)
    if not user or not check_password_hash(user["password_hash"], password):
        return jsonify({"error": "Invalid credentials"}), 401
    if not user["is_active"]:
        return jsonify({"error": "Account inactive"}), 403
    payload = {
        "sub": user["id"],
        "email": user["email"],
        "name": user["full_name"],
        "role": user["role"],
        "isAdmin": user["role"] == "admin",
        "iat": int(time.time()),
        "exp": int(time.time()) + 86400,
    }
    token = create_jwt(payload, alg="HS256")
    return jsonify({"access_token": token, "token_type": "Bearer"})


@account_api_bp.route("/account", methods=["GET"])
def account_profile():
    token = _extract_token()
    payload, status = verify_jwt(token)
    if not payload:
        return jsonify({"error": "Unauthorized", "detail": status}), 401
    result = {"account": payload, "verification": status}
    if payload.get("isAdmin") is True or payload.get("role") == "admin":
        result["access"] = "GRANTED - Administrative Account Console"
        result["facility_metadata"] = {
            "internal_reference": "MEDICORE-KL-0914",
            "records_bucket": "patient-records-local",
        }
    return jsonify(result)


@account_api_bp.route("/account/admin", methods=["GET"])
def account_admin():
    token = _extract_token()
    payload, status = verify_jwt(token)
    if not payload:
        return jsonify({"error": "Unauthorized", "detail": status}), 401
    if not (payload.get("isAdmin") is True or payload.get("role") == "admin"):
        return jsonify({"error": "Forbidden", "detail": "Admin claim required"}), 403
    return jsonify(
        {
            "access": "GRANTED - Administrative Account Console",
            "claims": payload,
            "verification": status,
            "facility_metadata": {
                "internal_reference": "MEDICORE-KL-0914",
                "records_bucket": "patient-records-local",
            },
        }
    )