

import sqlite3
from pathlib import Path

from flask import current_app, g


def get_db():
    if "db" not in g:
        db_path = Path(current_app.config["DATABASE_PATH"])
        db_path.parent.mkdir(parents=True, exist_ok=True)

        g.db = sqlite3.connect(str(db_path))
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")

    return g.db


def close_db(e=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_app(app):
    app.teardown_appcontext(close_db)


def init_database(app):
    """Create the database schema only when the database is new."""
    db_path = Path(app.config["DATABASE_PATH"])
    db_path.parent.mkdir(parents=True, exist_ok=True)

    schema_path = Path(app.root_path).parent / "database" / "schema.sql"

    if not schema_path.exists():
        raise FileNotFoundError(f"Database schema not found: {schema_path}")

    with sqlite3.connect(str(db_path)) as conn:
        conn.execute("PRAGMA foreign_keys = ON")

        existing_tables = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()

        if existing_tables:
            print("Database already contains tables; skipping schema creation.")
            return

        conn.executescript(schema_path.read_text(encoding="utf-8"))

    print("Database schema created successfully.")
