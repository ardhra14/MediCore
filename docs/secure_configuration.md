# Secure Configuration

Vulnerable behavior is enabled by default so the listed vulnerabilities work on any hosted URL.

To disable intentional vulnerabilities:
- Set `TRAINING_MODE=0` in `.env` or as a host environment variable.

In secure mode:
- The weak cookie/session hijacking path is disabled.
- The 2FA bypass header is ignored.
- JWT verification still demonstrates its weakness unless the code is patched; use TRAINING_MODE only on systems you own.

For a production hospital deployment, patch the vulnerable code paths and use a strong SECRET_KEY, HTTPS, and DEBUG=0.
