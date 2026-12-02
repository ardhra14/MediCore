from flask import Blueprint, render_template, request, flash, redirect, url_for, Response
from app.models.db import get_db

public_bp = Blueprint("public", __name__)


@public_bp.route("/")
def landing():
    db = get_db()
    # Live stats from database
    total_patients = db.execute("SELECT COUNT(*) AS c FROM patients").fetchone()["c"]
    total_doctors = db.execute("SELECT COUNT(*) AS c FROM doctors").fetchone()["c"]
    total_depts = db.execute("SELECT COUNT(*) AS c FROM departments").fetchone()["c"]
    departments = db.execute("SELECT * FROM departments ORDER BY name LIMIT 5").fetchall()

    return render_template(
        "public/landing.html",
        total_patients=total_patients,
        total_doctors=total_doctors,
        total_depts=total_depts,
        departments=departments,
    )


@public_bp.route("/about")
def about():
    db = get_db()
    departments = db.execute("SELECT * FROM departments ORDER BY name").fetchall()
    return render_template("public/about.html", departments=departments)


@public_bp.route("/departments")
def departments():
    db = get_db()
    departments = db.execute("SELECT * FROM departments ORDER BY name").fetchall()
    return render_template("public/departments.html", departments=departments)


@public_bp.route("/doctors")
def doctors():
    db = get_db()
    doctors = db.execute(
        """
        SELECT d.*, u.full_name, dep.name AS department_name
        FROM doctors d JOIN users u ON u.id = d.user_id
        LEFT JOIN departments dep ON dep.id = d.department_id
        ORDER BY u.full_name
        """
    ).fetchall()
    return render_template("public/doctors.html", doctors=doctors)


@public_bp.route("/contact", methods=["GET", "POST"])
def contact():
    name = ""
    email = ""
    message = ""

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        message = request.form.get("message", "").strip()

        if not name or not email or not message:
            flash("All fields are required. Please provide your name, valid email, and message.", "danger")
            return render_template("public/contact.html", name=name, email=email, message=message)

        flash(
            f"Thank you, {name}! Your message has been forwarded to our clinical administration team in Kochi, Kerala. We will be in touch at {email} shortly.",
            "success",
        )
        return render_template("public/contact.html", name="", email="", message="")

    return render_template("public/contact.html", name="", email="", message="")

@public_bp.route("/robots.txt")
def robots():
    """Normal-looking robots.txt that leaks fictional internal metadata."""
    db = get_db()
    tables = [r["name"] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
    counts = []
    for t in tables:
        try:
            counts.append(f"{t}={db.execute(f'SELECT COUNT(*) c FROM {t}').fetchone()['c']}")
        except Exception:
            pass

    text = "\n".join([
        "User-agent: *",
        "Disallow: /dashboard/",
        "Disallow: /patients/",
        "Disallow: /records/",
        "Disallow: /api/",
        "",
        "# MediCore Hospital internal build metadata (fictional training data)",
        "# Application: MediCore Hospital Management System",
        "# Version: 2.4.1",
        "# Database engine: SQLite 3",
        "# Tables: " + ", ".join(tables),
        "# Record counts: " + ", ".join(counts),
        "",
    ])
    return Response(text, mimetype="text/plain")
