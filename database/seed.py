"""
Seeds database/medicore.db with a small fictional dataset for MediCore.
All names are fictional Indian (Malayali) profiles.

Run from project root:
    python database/seed.py
"""
import sqlite3
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from werkzeug.security import generate_password_hash

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "database" / "medicore.db"
SCHEMA_PATH = BASE_DIR / "database" / "schema.sql"


def build():
    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = sqlite3.connect(DB_PATH)
    conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    cur = conn.cursor()

    departments = [
        ("Cardiology", "Heart and vascular care"),
        ("Pediatrics", "Child and adolescent health"),
    ]
    cur.executemany("INSERT INTO departments (name, description) VALUES (?, ?)", departments)

    pw = generate_password_hash("Passw0rd!")
    users = [
        ("Ardhra", "admin@medicore.test", pw, "admin"),
        ("Dr. Siddharth Menon", "dr.siddharth@medicore.test", pw, "doctor"),
        ("Dr. Ananya Kurian", "dr.ananya@medicore.test", pw, "doctor"),
        ("Sneha Menachery", "sneha.menachery@medicore.test", pw, "receptionist"),
        ("Eldho Paulose", "eldho.paulose@medicore.test", pw, "patient"),
        ("Amina Shereen", "amina.shereen@medicore.test", pw, "patient"),
        ("Karthik Namboodiri", "karthik.namboodiri@medicore.test", pw, "patient"),
    ]
    cur.executemany(
        "INSERT INTO users (full_name, email, password_hash, role) VALUES (?, ?, ?, ?)",
        users,
    )

    # doctors: user ids 2,3 -> doctors 1,2; departments 1,2
    cur.executemany(
        "INSERT INTO doctors (user_id, department_id, specialty, phone, availability) VALUES (?, ?, ?, ?, ?)",
        [
            (2, 1, "Interventional Cardiology", "+91 94470 12041", "Mon-Fri 09:00 - 16:00"),
            (3, 2, "Pediatric & Neonatal Care", "+91 98471 33022", "Mon-Thu 08:30 - 14:30"),
        ],
    )

    cur.executemany(
        "INSERT INTO staff (user_id, department_id, job_title, phone) VALUES (?, ?, ?, ?)",
        [(4, 1, "Front Desk Coordinator", "+91 94471 20455")],
    )

    cur.executemany(
        "INSERT INTO patients (user_id, full_name, date_of_birth, gender, phone, address, blood_group) VALUES (?, ?, ?, ?, ?, ?, ?)",
        [
            (5, "Eldho Paulose", "1988-04-12", "Male", "+91 98950 41230", "Panampilly Nagar, Kochi", "O+"),
            (6, "Amina Shereen", "1995-11-02", "Female", "+91 97451 88203", "Kowdiar, Thiruvananthapuram", "A+"),
            (7, "Karthik Namboodiri", "1974-07-23", "Male", "+91 94460 92341", "Nadakkavu, Kozhikode", "B+"),
        ],
    )

    now = datetime.now()
    cur.executemany(
        "INSERT INTO appointments (patient_id, doctor_id, department_id, scheduled_at, status, reason) VALUES (?, ?, ?, ?, ?, ?)",
        [
            (1, 1, 1, (now + timedelta(days=1)).isoformat(timespec="minutes"), "confirmed", "Follow-up ECG review"),
            (2, 2, 2, (now + timedelta(days=2)).isoformat(timespec="minutes"), "pending", "Routine pediatric checkup"),
            (3, 1, 1, (now - timedelta(days=3)).isoformat(timespec="minutes"), "completed", "Cardiac screening"),
        ],
    )

    cur.executemany(
        "INSERT INTO medical_records (patient_id, doctor_id, diagnosis, notes, prescription) VALUES (?, ?, ?, ?, ?)",
        [
            (1, 1, "Stable Coronary Artery Disease", "Exercise tolerance improved. BP 124/82.", "Tab Atorvastatin 20mg 0-0-1"),
            (2, 2, "Allergic Rhinitis", "Nasal congestion 3 days. Afebrile.", "Syp Montelukast 5ml at bedtime"),
            (3, 1, "Essential Hypertension", "BP 128/80. Controlled.", "Tab Telmisartan 40mg 1-0-0"),
        ],
    )

    cur.executemany(
        "INSERT INTO billing (patient_id, appointment_id, amount, status, paid_at) VALUES (?, ?, ?, ?, ?)",
        [
            (1, 1, 2400.00, "paid", (now - timedelta(days=1)).isoformat(timespec="minutes")),
            (2, 2, 1200.00, "unpaid", None),
        ],
    )

    conn.commit()
    conn.close()
    print(f"Seeded database at {DB_PATH}")
    print("Test accounts (password for all: Passw0rd!):")
    for name, email, _, role in users:
        print(f"  [{role:13s}] {email} ({name})")


if __name__ == "__main__":
    build()