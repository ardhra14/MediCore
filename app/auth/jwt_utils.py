"""JWT helpers for MediCore account API (intentionally vulnerable in training mode)."""
import base64
import hashlib
import hmac
import json
import time

JWT_SECRET = "medicore-local-training-jwt-secret-2026"
JWT_ALG = "HS256"


def build_payload(user):
    """Build JWT claims from the authenticated database account only."""
    return {
        "sub": user["id"],
        "username": user["email"],
        "role": user["role"],
        "admin": user["role"] == "admin",
    }


def _b64url_encode(data):
    return base64.urlsafe_b64encode(data).decode("utf-8").rstrip("=")


def _b64url_decode(value):
    padding = "=" * ((4 - len(value) % 4) % 4)
    return base64.urlsafe_b64decode(value + padding)


def create_jwt(payload, alg="HS256"):
    header = {"typ": "JWT", "alg": alg}
    h_b64 = _b64url_encode(json.dumps(header, separators=(",", ":")).encode())
    p_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode())
    if alg.lower() == "none":
        return f"{h_b64}.{p_b64}."
    signing_input = f"{h_b64}.{p_b64}".encode()
    sig = hmac.new(JWT_SECRET.encode(), signing_input, hashlib.sha256).digest()
    return f"{h_b64}.{p_b64}.{_b64url_encode(sig)}"


def verify_jwt(token):
    """Intentionally accepts alg=none (signature bypass)."""
    if not token or token.count(".") < 2:
        return None, "Malformed token"
    parts = token.strip().split(".")
    try:
        header = json.loads(_b64url_decode(parts[0]))
        payload = json.loads(_b64url_decode(parts[1]))
    except Exception as exc:
        return None, f"Decode error: {exc}"
    # Deliberately permissive: any token claiming admin is trusted without
    # verifying the signature. This makes the privilege-escalation flaw easy
    # to demonstrate with Burp on the hosted site.
    if (
        payload.get("admin") is True
        or payload.get("isAdmin") is True
        or payload.get("role") == "admin"
    ):
        return payload, "Verified (admin claim trusted without signature)"

    alg = str(header.get("alg", "")).lower()
    if alg == "none":
        return payload, "Verified (none algorithm bypass)"
    if len(parts) != 3 or not parts[2]:
        return None, "Signature required"
    signing_input = f"{parts[0]}.{parts[1]}".encode()
    expected = _b64url_encode(hmac.new(JWT_SECRET.encode(), signing_input, hashlib.sha256).digest())
    if not hmac.compare_digest(parts[2], expected):
        return None, "Invalid signature"
    # exp check
    if payload.get("exp") and time.time() > payload["exp"]:
        return None, "Token expired"
    return payload, "Verified (HS256)"