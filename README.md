<p align="center">
  <img src="app/static/images/logo.svg" alt="MediCore Healthcare Systems" width="280">
</p>

<h3 align="center">Enterprise Healthcare Operating System &amp; Clinical Administration Platform</h3>

<p align="center">
  A full-stack hospital and clinical practice administration suite engineered for modern healthcare facilities — featuring role-based clinical workflows, electronic health records (EMR), automated invoicing, real-time analytics telemetry, and an isolated cybersecurity penetration-testing lab.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.9%2B-blue?logo=python&logoColor=white" alt="Python 3.9+">
  <img src="https://img.shields.io/badge/Framework-Flask%203.0-teal?logo=flask&logoColor=white" alt="Flask 3.0">
  <img src="https://img.shields.io/badge/Database-SQLite%203-003B57?logo=sqlite&logoColor=white" alt="SQLite 3">
  <img src="https://img.shields.io/badge/UI-Bootstrap%205.3%20%7C%20Chart.js-purple" alt="Bootstrap 5.3">
  <img src="https://img.shields.io/badge/License-MIT-green" alt="MIT License">
  <img src="https://img.shields.io/badge/Tests-24%20Passed-success" alt="Tests Passed">
</p>

---

## Table of Contents

- [Overview](#overview)
- [Key Features](#key-features)
- [System Architecture](#system-architecture)
- [Database Schema (ERD)](#database-schema-erd)
- [Role-Based Access Control (RBAC)](#role-based-access-control-rbac)
- [Application Security Architecture](#application-security-architecture)
- [Isolated Security Lab (Educational Penetration Testing)](#isolated-security-lab-educational-penetration-testing)
- [Technology Stack](#technology-stack)
- [Installation & Setup](#installation--setup)
- [Pre-Configured Test Accounts](#pre-configured-test-accounts)
- [Running Automated Tests](#running-automated-tests)
- [Project Directory Structure](#project-directory-structure)
- [Contributing](#contributing)
- [License](#license)

---

## Overview

**MediCore** is a comprehensive hospital information management platform designed to unify administrative, clinical, and patient-facing workflows into a secure, responsive interface styled with a modern Black &amp; Clinical Green theme (`#0F172A` &amp; `#16A34A` / `#22C55E`).

The platform provides role-segregated portals for:
1. **System Administrators (Ardhra)**: System-wide governance, staff and doctor onboarding, department configuration, and clinical oversight.
2. **Physicians &amp; Specialists**: Daily appointment rosters, longitudinal patient health history, clinical progress note authoring, and electronic prescriptions (EMR).
3. **Front Desk &amp; Receptionists**: Patient intake, appointment booking, rescheduling, and billing invoicing.
4. **Patients**: Self-service appointment booking, upcoming visit tracking, and confidential access to personal medical records.

In addition to hardened production authentication, MediCore includes an **isolated cybersecurity lab** containing several intentionally vulnerable authentication and authorization mechanisms for authorized penetration testing, vulnerability assessment, and educational training.

---

## Key Features

### 1. Clinical Operations &amp; Electronic Medical Records (EMR)
- **Patient Registry &amp; Search**: Filterable directory by name, phone, locality, blood group, and gender.
- **Doctor &amp; Specialist Roster**: Clinical credentialing across Cardiology, Pediatrics, Orthopedics, Dermatology, and General Medicine.
- **Appointment Scheduling**: Multi-state appointment lifecycle (`pending` &rarr; `confirmed` &rarr; `completed` / `cancelled`).
- **Electronic Health Records**: Structured clinical progress notes, diagnostic summaries, and physician prescriptions.

### 2. Hospital Governance &amp; Administration
- **Department Hierarchy**: Organizational unit management with real-time staff, physician, and appointment counts.
- **Staff Credentialing**: Role assignments for receptionists, triage nurses, and intake coordinators.
- **Patient Billing &amp; Invoicing**: Itemized medical services, GSTIN tax calculations, invoice state tracking (`unpaid`, `paid`, `overdue`), and printable receipts.

### 3. Analytics &amp; Reporting
- **Caseload Telemetry**: Interactive Chart.js doughnut visualizations of appointment distribution.
- **Specialist Workload Metrics**: Breakdown of patient visits and completion rates per physician.
- **Data Export**: One-click CSV generation for Appointments, Invoices, and Patient directories.

---

## System Architecture

```mermaid
graph TD
    Client["Web Browser Client"] --> WebServer["Flask Application Engine (WSGI)"]
    WebServer --> SecMiddleware["Security & Auth Middleware\n(CSPRNG Sessions, Rate Limiting, RBAC Guards)"]
    SecMiddleware --> AppBlueprints["Production Modules\n(Patients, Doctors, Appointments, EMR, Billing, Reports)"]
    SecMiddleware -. "SECURITY_LAB_ENABLED=1\nHost: 127.0.0.1 / localhost" .-> SecurityLab["Isolated Security Lab\n(CWE-640 & CWE-384 Blueprints)"]
    AppBlueprints --> ProdDB[("SQLite Database\nmedicore.db (10 Relational Tables)")]
    SecurityLab --> LabDB[("Lab Tables\nvuln_reset_tokens, vuln_sessions")]
```

---

## Database Schema (ERD)

```mermaid
erDiagram
    USERS ||--o| DOCTORS : "has profile"
    USERS ||--o| STAFF : "has profile"
    USERS ||--o| PATIENTS : "has account"
    USERS ||--o{ SESSIONS : "owns"
    USERS ||--o{ PASSWORD_RESETS : "requests"
    DEPARTMENTS ||--o{ DOCTORS : "employs"
    DEPARTMENTS ||--o{ STAFF : "employs"
    DEPARTMENTS ||--o{ APPOINTMENTS : "schedules in"
    PATIENTS ||--o{ APPOINTMENTS : "books"
    PATIENTS ||--o{ MEDICAL_RECORDS : "receives"
    PATIENTS ||--o{ INVOICES : "billed"
    DOCTORS ||--o{ APPOINTMENTS : "consults"
    DOCTORS ||--o{ MEDICAL_RECORDS : "authors"
    INVOICES ||--o{ INVOICE_ITEMS : "contains"
```

---

## Role-Based Access Control (RBAC)

MediCore enforces strict server-side authorization checks on every endpoint using `@login_required` and `@roles_required` decorators:

| Capability / Route | Administrator (`admin`) | Physician (`doctor`) | Receptionist (`receptionist`) | Patient (`patient`) |
|---|:---:|:---:|:---:|:---:|
| System Dashboard &amp; Clinical Overview | &#10004; | &#10004; | &#10004; | &#10004; *(Personalized)* |
| Manage Staff &amp; Doctors (`/staff`, `/doctors`) | &#10004; | &#10008; | &#10008; | &#10008; |
| Manage Clinical Departments (`/departments`) | &#10004; | View Only | View Only | View Only |
| Patient Intake &amp; Registration | &#10004; | &#10004; | &#10004; | Self-Register |
| Patient Directory Search (`/patients/`) | &#10004; | &#10004; | &#10004; | &#10008; *(Own Profile Only)* |
| View Patient Medical Records (`/records/`) | &#10004; | &#10004; | &#10008; | &#10008; *(Own Record Only)* |
| Author Medical Record / Prescription | &#10004; | &#10004; | &#10008; | &#10008; |
| Schedule &amp; Update Appointments | &#10004; | Status Only | &#10004; | Self-Book Only |
| Billing &amp; Invoices (`/billing`) | &#10004; | &#10008; | &#10004; | View Own Invoice |
| System Reports &amp; CSV Exports | &#10004; | &#10008; | &#10004; | &#10008; |

---

## Application Security Architecture

### 1. Password Security
- Passwords are never stored in plaintext. Passwords are salted and hashed using PBKDF2-HMAC-SHA256 (`werkzeug.security`) with 600,000 iterations.
- Minimum password length of 8 characters enforced at registration, password reset, and user creation.

### 2. Session Management
- Session tokens are generated using `secrets.token_urlsafe(32)` providing 256 bits of CSPRNG entropy.
- Tokens are stored server-side in the `sessions` table and verified against active user status.
- Cookies are transmitted with `HttpOnly=True`, `SameSite=Lax`, and `Secure=True` when behind TLS.
- Password change automatically revokes all other active sessions for that user account.

### 3. Server-Side Login Rate Limiting
- MediCore tracks login failures per email and client IP (`_LOGIN_ATTEMPTS`).
- After **5 consecutive failed attempts**, login requests for that key are locked out for **15 minutes**.
- Rate limiting is enforced server-side in memory and cannot be bypassed by clearing cookies or opening private browsing windows.

### 4. Email Verification &amp; OTP Challenges
- New patient registrations create an inactive account until a 6-digit one-time code is verified at `/verify-registration`.
- OTPs are generated with `secrets.randbelow`, stored in the `otp_codes` table, expire after 5 minutes, are single-use, and are invalidated whenever a new code is issued.
- Registration OTP verification is rate limited (5 failed attempts per email/IP locks the challenge for 15 minutes); resend requests are rate limited as well.
- Accounts created inactive cannot sign in; the sign-in page links to `/resend-verification` for resuming an unfinished registration.
- Verified users may additionally enable optional login 2FA from **Settings → Two-Factor Authentication**.
- Because no mail provider is configured in this demo, codes are displayed on screen instead of being emailed.

### 5. Cross-Site Request Forgery (CSRF) Protection
- State-changing `POST` requests require a valid cryptographic CSRF token generated via `Flask-WTF`.
- CSRF tokens are injected automatically into forms and validated on submission.

### 6. Injection Prevention &amp; Output Encoding
- **SQL Injection**: All database operations use SQLite parameterized queries (`?` placeholders) through Python's `sqlite3` cursor. No user input is directly concatenated into SQL.
- **Cross-Site Scripting (XSS)**: Jinja2 autoescaping is active across all templates.

### 7. Security Headers
The application automatically attaches defense-in-depth HTTP security headers to every response:
- `X-Frame-Options: SAMEORIGIN` (prevents clickjacking)
- `X-Content-Type-Options: nosniff` (prevents MIME type sniffing)
- `X-XSS-Protection: 1; mode=block`
- `Referrer-Policy: strict-origin-when-cross-origin`

---

## Isolated Security Lab (Educational Penetration Testing)

MediCore houses seven intentionally vulnerable security lab exercises located in `security_lab/`. These exist exclusively for security researchers, students, and penetration testers to understand real-world authentication and application flaws.

### Lab Safety Guardrails
- **Disabled by default**: `SECURITY_LAB_ENABLED=0` in `config.py` and `.env`.
- **Localhost Bound**: A `before_request` hook returns HTTP 403 Forbidden if the request `Host` is not `127.0.0.1` or `localhost`.
- **Data Isolation**: The lab maintains its own separate tables (`vuln_reset_tokens`, `vuln_sessions`, `vuln_2fa_codes`) and never shares state with production authentication.

### Vulnerability 1: Weak Password Recovery (CWE-640, CWE-330)
- **Endpoint**: `/lab/password-recovery/forgot-password` &amp; `/lab/password-recovery/reset/<token>`
- **Flaw**: Reset tokens are computed using deterministic string formatting:
  `f"{user['id'] % 100:02d}{now.hour * 60 + now.minute:04d}"` (easily guessable).
- **Remediation**: Use `secrets.token_urlsafe(32)`, store only a SHA-256 hash, and enforce 15-minute single-use expiry.

### Vulnerability 2: Insecure Session Management (CWE-384, CWE-330)
- **Endpoint**: `/lab/session-demo/login` &amp; `/lab/session-demo/whoami`
- **Flaw**: The session cookie (`lab_session`) is set directly to sequential integers lacking `HttpOnly` and `SameSite` flags.
- **Remediation**: Issue high-entropy 256-bit CSPRNG tokens with `HttpOnly`, `SameSite=Lax`, and `Secure` attributes.

### Vulnerability 3: Two-Factor Authentication (2FA) Bypass (CWE-304, CWE-287)
- **Endpoint**: `/lab/2fa/login` &amp; `/lab/2fa/verify`
- **Flaw**: OTP verification can be bypassed via header (`X-Bypass-2FA: true`), universal master codes (`000000`), or step-skipping parameters (`?skip_2fa=1`).
- **Remediation**: Cryptographically verify OTP codes server-side against the authenticated session, reject unrecognized bypass headers, and avoid universal backdoor codes.

### Vulnerability 4: Rate Limit Bypass & Missing Rate Limiting (CWE-307)
- **Endpoint**: `/lab/rate-limit/` (`/verify-otp-vulnerable` &amp; `/verify-otp-header-bypass`)
- **Flaw**: An unthrottled 4-digit PIN verification endpoint allows automated brute-force attacks, while a header-bypass endpoint allows evading limits via `X-Forwarded-For`.
- **Remediation**: Enforce server-side rate limits on remote socket addresses, progressive lockouts, and CAPTCHAs.

### Vulnerability 5: JWT Signature Bypass & Privilege Escalation (CWE-347, CWE-345)
- **Endpoint**: `/lab/jwt/` (`/login`, `/admin`, `/forge`)
- **Flaw**: The JWT parser accepts tokens with `alg: "none"` and skips cryptographic signature validation, allowing patients to modify `{"isAdmin": false}` to `{"isAdmin": true}` to gain administrative portal access.
- **Remediation**: Whitelist permitted signing algorithms (e.g. HS256), strictly reject `alg: "none"`, and verify HMAC signatures before trusting claims.

### Vulnerability 6: Technical Information Disclosure (CWE-200, CWE-209)
- **Endpoint**: `/lab/info-disclosure/diagnostics`
- **Flaw**: Exposed diagnostic endpoint exposes absolute server filesystem paths, Python interpreter paths, session configuration attributes, database schemas, and framework routing maps.
- **Remediation**: Disable diagnostic endpoints in production, restrict administrative telemetry behind internal network boundaries, and ensure error handlers mask technical traces.

### Vulnerability 7: Cookie Manipulation & Role Escalation (CWE-345, CWE-287)
- **Endpoint**: `/lab/cookie-manipulation/` (`/login`, `/dashboard`, `/admin`, `/logout`)
- **Flaw**: Authentication and authorization are carried in an unsigned, client-controlled JSON cookie (`username`, `user_id`, `role`, `authenticated`). The server trusts the cookie without verifying its integrity, so editing `role` from `user` to `admin` grants access to the simulated admin console (`/lab/cookie-manipulation/admin`). A secure comparison mode using Flask's signed session is also demonstrated.
- **Remediation**: Never trust client-supplied authorization data. Use server-side sessions with cryptographically signed cookies, validate roles against a server-side data store, reject tampered cookies, and invalidate sessions on logout.

For complete reproduction walkthroughs, refer to [`docs/security_testing.md`](docs/security_testing.md).

---

## Technology Stack

| Layer | Component | Notes |
|---|---|---|
| **Frontend** | HTML5, Modern CSS3, JavaScript (ES6+) | Black &amp; Clinical Green palette (`#0F172A`, `#16A34A`), responsive sidebar |
| **Styling** | Custom CSS + Bootstrap 5.3 | Responsive flexbox/grid layout, modern clinical design system |
| **Icons** | Bootstrap Icons 1.11 | Full CRUD action icons (Add, Edit, View, Delete, Filter, Search) |
| **Visualizations** | Chart.js 4.4 | Real-time clinical appointment telemetry |
| **Backend** | Python 3.9+, Flask 3.0+ | Modular Flask Blueprint architecture |
| **Security** | Werkzeug 3.0+ | PBKDF2-HMAC-SHA256 password hashing, CSPRNG tokens, rate limiting |
| **Database** | SQLite 3 | 10 relational tables with cascading foreign keys (`PRAGMA foreign_keys = ON`) |
| **Testing** | Python `unittest` &amp; `pytest` | 34 automated tests covering auth, email OTP verification, 2FA, RBAC, CRUD, and all seven lab flows |

---

## Installation &amp; Setup

### Prerequisites
- Python 3.9, 3.10, 3.11, or 3.12
- Git

### 1. Clone the Repository
```bash
git clone https://github.com/ardhra14/MediCore.git
cd MediCore
```

### 2. Set Up Virtual Environment

**On Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\activate
```

**On macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables
```bash
# Windows PowerShell
Copy-Item .env.example .env

# macOS / Linux
cp .env.example .env
```
*(The default configuration in `.env.example` is ready for immediate local testing).*

### 5. Seed the Database
```bash
python database/seed.py
```
This initializes the database schema from `database/schema.sql` and loads realistic Indian (Malayali) healthcare provider profiles, clinical departments, appointments, and medical records.

### 6. Run the Application
```bash
python run.py
```
Open your browser and navigate to: **http://127.0.0.1:5000**

---

## Pre-Configured Test Accounts

All pre-seeded test accounts use the password: **`Passw0rd!`**

| Role | Name | Email Address | Department / Title |
|---|---|---|---|
| **Administrator** | Ardhra | `admin@medicore.test` | System Administration &amp; Hospital Management |
| **Doctor** | Dr. Siddharth Menon | `dr.siddharth@medicore.test` | Interventional Cardiology |
| **Doctor** | Dr. Ananya Kurian | `dr.ananya@medicore.test` | Pediatric &amp; Neonatal Care |
| **Doctor** | Dr. Mathew Varghese | `dr.mathew@medicore.test` | Orthopedic Surgery &amp; Arthroscopy |
| **Doctor** | Dr. Fathima Beevi | `dr.fathima@medicore.test` | Clinical &amp; Aesthetic Dermatology |
| **Receptionist** | Sneha Menachery | `sneha.menachery@medicore.test` | Senior Front Desk Coordinator |
| **Receptionist** | Rahul Pillai | `rahul.pillai@medicore.test` | Clinical Pharmacist &amp; Intake Specialist |
| **Patient** | Eldho Paulose | `eldho.paulose@medicore.test` | Outpatient (#PT-0001) |
| **Patient** | Amina Shereen | `amina.shereen@medicore.test` | Outpatient (#PT-0002) |
| **Patient** | Karthik Namboodiri | `karthik.namboodiri@medicore.test` | Outpatient (#PT-0003) |
| **Patient** | Reshma Susan Cherian | `reshma.cherian@medicore.test` | Outpatient (#PT-0004) |
| **Patient** | Vinu Balakrishnan | `vinu.balakrishnan@medicore.test` | Outpatient (#PT-0005) |

---

## Running Automated Tests

MediCore includes an automated 34-point unit test suite verifying:
- Public pages and interactive contact forms
- User registration with email OTP verification, resend, login, rate-limiting, and logout
- Functional OTP-based two-factor authentication (2FA) and 2FA rate limiting
- Secure cryptographic password reset flow
- Full CRUD operations for Patients, Doctors, Appointments, Medical Records, Departments, and Staff
- Role-based access control restrictions (patient and doctor role barriers)
- All seven intentionally vulnerable security lab mechanisms and exploit verifications:
  1. Predictable password recovery (CWE-640)
  2. Sequential session IDs (CWE-384)
  3. Two-factor authentication bypass (CWE-304/CWE-287)
  4. Missing rate limiting & IP header spoofing (CWE-307)
  5. JWT privilege escalation via alg: none (CWE-347/CWE-345)
  6. Technical diagnostic information disclosure (CWE-200/CWE-209)
  7. Unsigned client cookie role escalation (CWE-345/CWE-287)

Run the test suite with standard library `unittest`:
```bash
python -m unittest tests/test_basic.py
```

Or with `pytest`:
```bash
pytest tests/
```

---

## Project Directory Structure

```
MediCore/
├── .github/
│   └── workflows/
│       └── test.yml                # Automated CI pipeline
├── app/
│   ├── auth/                       # Production authentication & session management
│   │   ├── routes.py               # Login, register, logout, rate limiting, secure reset
│   │   ├── utils.py                # CSPRNG session generator, auth decorators, RBAC checks
│   │   └── __init__.py
│   ├── models/                     # Database access layer
│   │   ├── db.py                   # SQLite connection provider & transaction management
│   │   ├── user.py                 # User CRUD & password updates
│   │   └── __init__.py
│   ├── routes/                     # Application feature modules (Blueprints)
│   │   ├── appointments.py         # Scheduling & status workflows
│   │   ├── billing.py              # Invoicing, GST tax receipts, payment ledger
│   │   ├── dashboard.py            # Clinical overview & Chart.js telemetry
│   │   ├── departments.py          # Hospital clinical division management
│   │   ├── doctors.py              # Specialist profiles & availability schedules
│   │   ├── medical_records.py      # EMR consultations, progress notes, prescriptions
│   │   ├── patients.py             # Patient registry, search, demographic profiles
│   │   ├── public.py               # Landing page, about, interactive contact desk
│   │   ├── reports.py              # Department performance & CSV exports
│   │   ├── settings.py             # Profile management, password change, active sessions
│   │   └── staff.py                # Administrative & front-desk staff roster
│   ├── static/
│   │   ├── css/styles.css          # Modern Black & Clinical Green SaaS design system
│   │   ├── images/                 # Favicon, SVG logos, AI-generated clinic images
│   │   └── js/app.js               # Responsive sidebar drawer, toast notifications
│   └── templates/                  # Modular Jinja2 template hierarchy
├── database/
│   ├── schema.sql                  # Complete relational schema (10 tables + indexes)
│   └── seed.py                     # Realistic Indian / Malayali sample data generator
├── docs/
│   ├── architecture.md             # Technical architecture & security specifications
│   └── security_testing.md         # Vulnerability reproduction guide & remediation
├── security_lab/                   # Isolated educational penetration-testing modules
│   ├── broken_password_recovery/   # CWE-640 / CWE-330 predictable reset token lab
│   ├── cookie_manipulation/        # CWE-345 / CWE-287 unsigned client cookie role escalation lab
│   ├── information_disclosure/     # CWE-200 / CWE-209 technical info disclosure lab
│   ├── insecure_session_management/# CWE-384 / CWE-330 guessable sequential session lab
│   ├── jwt_vulnerabilities/        # CWE-347 / CWE-345 JWT alg:none privilege escalation lab
│   ├── rate_limit_bypass/          # CWE-307 missing rate limiting & header bypass lab
│   └── vulnerable_2fa/             # CWE-304 / CWE-287 two-factor authentication bypass lab
├── tests/
│   └── test_basic.py               # Comprehensive 19-point test suite
├── .env.example                    # Environment variable template
├── .gitignore                      # Git exclusion rules (ignores database and secrets)
├── CONTRIBUTING.md                 # Contribution and security lab guidelines
├── LICENSE                         # MIT License
├── README.md                       # Repository documentation
├── requirements.txt                # Production & test dependencies
└── run.py                          # Application entry point (127.0.0.1:5000)
```

---

## Contributing

Please review [`CONTRIBUTING.md`](CONTRIBUTING.md) for code style guidelines, security rules, and pull request procedures. Note that the intentionally vulnerable mechanisms in `security_lab/` must remain preserved for educational testing.

---

## License

This project is licensed under the [MIT License](LICENSE).

---

*Disclaimer: All patient data, names, clinical diagnoses, and billing records in this repository are entirely fictional and generated for educational and portfolio demonstration purposes.*
