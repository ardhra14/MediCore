from app.models.db import get_db


def get_user_by_email(email):
    db = get_db()
    return db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()


def get_user_by_id(user_id):
    db = get_db()
    return db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def create_user(full_name, email, password_hash, role="patient", is_active=1):
    db = get_db()
    cur = db.execute(
        "INSERT INTO users (full_name, email, password_hash, role, is_active) "
        "VALUES (?, ?, ?, ?, ?)",
        (full_name, email, password_hash, role, is_active),
    )
    db.commit()
    return cur.lastrowid


def activate_user(user_id):
    """Mark a user account as verified/active after OTP confirmation."""
    db = get_db()
    db.execute("UPDATE users SET is_active = 1 WHERE id = ?", (user_id,))
    db.commit()


def update_password(user_id, password_hash):
    db = get_db()
    db.execute("UPDATE users SET password_hash = ? WHERE id = ?", (password_hash, user_id))
    db.commit()
