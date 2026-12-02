# Hospital Management System MVP

A minimal, compliance-first Hospital Management System MVP for a biomedical student's project.

## Capabilities

1. **Digital patient onboarding**: Multi-section admission form with auto-generated hospital number (`HMS-YYYY-NNNN`), baseline vitals, and mandatory affirmative informed consent (`Consent`).
2. **Ward-based clinical access**: Doctors, nurses, charge nurses, and matrons can view and edit only patients in wards where they hold a current `Assignment`. Ending an assignment or deactivating an account revokes access immediately.
3. **Support & non-clinical requests**: Support staff and store keepers can submit and act on `MaterialRequest` and `SupportRequest` tickets routed by role, with zero access to clinical patient data.
4. **Nurse escalations**: Nurses can raise peer or superior escalations (`CHARGE_NURSE`, `MATRON`, `DOCTOR`) with HTMX status updates and a polled notification badge.
5. **Immutable audit trail**: Append-only `AuditLog` capturing `CREATE`, `UPDATE` (with field-level before/after diffs), and clinical `VIEW` events. Read-only per-patient audit trail is visible to assigned doctors, matron, and admin.

## Tech Stack

- Python 3.11+ & Django 5
- Django Templates + HTMX + Tailwind CSS (CDN)
- SQLite (local development) / PostgreSQL (production)

## Local Setup & Run

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env

python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

`seed_demo` creates 2 wards (`GMW-01`, `SW-01`), users for all 7 roles, 5 patients with consent records, and sample requests/escalations, printing the generated local demo credentials to stdout.

## Running Tests

```bash
python manage.py check
pytest
```

## Policy, Security & Compliance Configuration

- **Data Retention (`DATA_RETENTION_DAYS`)**: Configurable in `.env` (default `2555` days). Must be aligned with the facility's records policy before production deployment. Patient and clinical records are never hard-deleted.
- **Session Timeout (`SESSION_COOKIE_AGE`)**: Default `1800` seconds (30 minutes) with `SESSION_SAVE_EVERY_REQUEST = True` and `SESSION_EXPIRE_AT_BROWSER_CLOSE = True` for shared clinical workstations.
- **Optional 2FA (`ENABLE_2FA`)**: `django-otp` (TOTP) is wired and hook-ready behind `ENABLE_2FA=True` in `.env` (disabled by default for local demo convenience; recommended for clinical and admin roles in production).
- **Production TLS & Encryption**: Use `DJANGO_SETTINGS_MODULE=config.settings.prod` behind a TLS-terminating proxy (`SECURE_SSL_REDIRECT`, HSTS, secure HttpOnly cookies). Ensure PostgreSQL storage volumes and backups are encrypted at rest.
- **Incident & Breach Runbook (NDPA 2023)**:
  1. **Contain**: Deactivate affected accounts (`is_active=False`), end compromised ward assignments, rotate `DJANGO_SECRET_KEY` and database credentials.
  2. **Assess & Log**: Preserve `AuditLog` entries and document incident facts, affected record categories, and remedial actions.
  3. **Notify**: Notify the facility's Data Protection Officer immediately, and notify the Nigeria Data Protection Commission (NDPC) within 72 hours where required under the NDPA 2023 (and affected individuals without undue delay for high-risk breaches).
