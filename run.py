"""
MediCore entry point.

Usage:
    python run.py
"""
import os

from app import create_app

app = create_app()

if __name__ == "__main__":
    host = "127.0.0.1"
    port = 5000
    # Local-only guard: intentional vulnerabilities must never run on a
    # publicly reachable interface.
    if app.config.get("VULNERABILITIES_ENABLED") and host not in {"127.0.0.1", "localhost"}:
        raise RuntimeError("Refusing to start vulnerable mode on a public interface.")
    app.run(host=host, port=port, debug=app.config["DEBUG"])