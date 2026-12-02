# MediCore Setup Guide

## Prerequisites
- Python 3.9+
- Git

## Installation
```bash
python -m venv .venv
# Windows
.\.venv\Scripts\activate
# macOS/Linux
source .venv/bin/activate
pip install -r requirements.txt
```

## Configure
Copy `.env.example` to `.env`. `TRAINING_MODE=1` by default.

## Seed database
```bash
python database/seed.py
```

## Run
```bash
python run.py
```
Open http://127.0.0.1:5000 (or the deployed hospital URL).

## Test accounts (password: Passw0rd!)
- admin@medicore.test (admin) — 2FA enabled; development OTP: `123456`
- dr.siddharth@medicore.test (doctor)
- dr.ananya@medicore.test (doctor)
- dr.mathew@medicore.test (doctor)
- dr.fathima@medicore.test (doctor)
- sneha.menachery@medicore.test (receptionist)
- eldho.paulose@medicore.test (patient)
- amina.shereen@medicore.test (patient)
- karthik.namboodiri@medicore.test (patient)
- reshma.cherian@medicore.test (patient)
- vinu.balakrishnan@medicore.test (patient)

## Real OTP email delivery
Set these in `.env` or host environment variables:
```text
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your-address@gmail.com
SMTP_PASSWORD=your-app-password
SMTP_FROM=no-reply@medicore.test
SMTP_USE_TLS=1
```
With these configured, verification codes are sent to the user's email address.
Without them, codes are written to `database/otp_delivery.log`.
