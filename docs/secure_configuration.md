# Secure Configuration

To disable intentional vulnerabilities:
- Set `TRAINING_MODE=0` in `.env`, or
- Set `APP_ENV=production` (or `FLASK_ENV=production`).

In secure mode:
- Vulnerabilities are disabled.
- Application refuses to start in production with training mode enabled.
- run.py binds to localhost only.

Production deployment should use a strong SECRET_KEY, HTTPS (SESSION_COOKIE_SECURE=1), and DEBUG=0.
```