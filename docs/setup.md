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
Copy `.env.example` to `.env` (training mode enabled by default).

## Seed database
```bash
python database/seed.py
```

## Run
```bash
python run.py
```
Open http://127.0.0.1:5000

## Test accounts (password: Passw0rd!)
- admin@medicore.test (admin)
- dr.siddharth@medicore.test (doctor)
- dr.ananya@medicore.test (doctor)
- sneha.menachery@medicore.test (receptionist)
- eldho.paulose@medicore.test (patient)
- amina.shereen@medicore.test (patient)
- karthik.namboodiri@medicore.test (patient)
```