# Security Policy

## Supported Versions
The latest `main` branch is supported.

## Reporting a Vulnerability
**Please do NOT open a public GitHub issue for security vulnerabilities.**
Report privately via GitHub's "Security > Report a vulnerability" tab (if
enabled) or contact the maintainer directly through GitHub.

## Secrets & Deployment Hardening
- Never commit `.env`, SSL private keys (`ssl/`), or the database (`instance/`).
  These are gitignored on purpose.
- The default admin account is `admin@windyprivatecloud.local` / `admin` — change the
  password immediately in any real deployment.
- Always set a strong `WINDY_SECRET_KEY` in `.env` (copy from `.env.example`).
