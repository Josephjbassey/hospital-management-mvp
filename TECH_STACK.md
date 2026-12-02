# Tech stack

The team is leaning toward Django, but the stack is not locked. This is the recommended default for the MVP. Alternatives should be compared only if they clearly serve the same scope with less work.

## Recommendation

| Layer | Choice | Notes |
| --- | --- | --- |
| Language | Python 3.11+ | Matches the Django 5 generation used in the scaffold prompt. |
| Application | Django 5 | Built-in auth, Groups, forms, admin, and a mature permissions model. |
| HTML | Django templates | Stable, auditable screens. No separate SPA for the MVP. |
| Interactivity | HTMX | Status updates, notification badge polling, and form partials without a React app. Alpine.js is optional for small client behaviour. |
| CSS | Tailwind CSS | CDN is acceptable for the MVP. |
| Components (optional) | Djinn UI | Optional CLI to copy editable Tailwind/Django component templates (buttons, inputs, cards, modals, dashboard layout). Data tables are not shipped yet and would be built by hand. |
| Database | SQLite (development), PostgreSQL (production) | One ORM, two backends. |
| Auth | Django auth + Groups | Custom user with roles; object-level checks via a ward-assignment mixin. |
| Hosting | Not fixed | Any host that can run Django and PostgreSQL with TLS and encrypted volumes. |

## Why this default

- The product is form-heavy and needs consistent, auditable screens, which Django templates handle well.
- Role-based access, sessions, CSRF, and password handling are already in the framework.
- HTMX keeps request and escalation workflows interactive without introducing a second frontend stack.
- PostgreSQL is a sound production default for health records and encrypted backups; SQLite keeps local setup light.

A single alternative worth considering, if the team later rejects Django, is a Python API (Django or FastAPI) with a separate frontend. That splits the work and is not recommended for this MVP.

## Project layout (planned)

```text
accounts/        # custom user, roles, authentication
wards/           # wards and assignments
patients/        # onboarding, patient files, consent capture
requests/        # material and support requests
escalations/     # nurse peer and superior escalations
audit/           # append-only audit log and trail views
templates/
static/
```

Placeholder folders already exist at the repository root. They will be replaced by Django apps when development starts.

## Compliance and security

These settings and practices are part of the stack, not optional polish. Details of the legal and product rules are in [PRD.md](PRD.md).

### Django security settings (production)

Enable at least the following in the production settings module (values driven by environment where appropriate):

- `SECURE_SSL_REDIRECT = True` so HTTP is redirected to HTTPS
- HTTP Strict Transport Security (HSTS), for example `SECURE_HSTS_SECONDS` with `SECURE_HSTS_INCLUDE_SUBDOMAINS` and `SECURE_HSTS_PRELOAD` once TLS is confirmed working
- Secure cookies: `SESSION_COOKIE_SECURE = True`, `CSRF_COOKIE_SECURE = True`, and `SESSION_COOKIE_HTTPONLY = True`
- CSRF protection left on for all browser forms; trusted origins set explicitly if a separate front-end host is ever used
- `SECURE_CONTENT_TYPE_NOSNIFF = True` and a conservative `SECURE_BROWSER_XSS_FILTER` / referrer policy as supported by the Django version
- `DEBUG = False` and `ALLOWED_HOSTS` set to the real hostname
- `SECRET_KEY`, database credentials, and any third-party keys loaded from the environment only

Local development may relax SSL redirect and secure cookies so `runserver` still works over HTTP. Those relaxations must not leak into production settings.

### Encryption at rest, backups, and secrets

- PostgreSQL data at rest should be encrypted with disk or volume encryption, or by using a managed PostgreSQL provider that encrypts storage.
- Backups (logical dumps or snapshots) should be encrypted in storage, and backup files must not be committed to the repository.
- Application media, if any, should live on an encrypted volume.
- Secrets stay in `.env` or a secret manager. `.env` is gitignored. `.env.example` lists variable names only.

### Append-only audit model

Preferred default: a custom immutable `AuditLog` model (actor, action, model name, object id, JSON before/after changes, timestamp, IP address). Application code should only insert rows. No update or delete APIs, and database permissions should deny updates/deletes for the app role if the host allows it.

`django-simple-history` is an acceptable alternative if it is configured so historical rows are not edited through the app and a read-only trail view can be built from them. A custom `AuditLog` is the simpler fit for also recording clinical views and for a single, obvious append-only table.

Patient and patient-record rows are not hard-deleted. If a record must be cancelled or corrected, store a new state and keep the history.

### Session timeout and password policy

- Use a session expiry appropriate for a shared clinical workstation, for example `SESSION_COOKIE_AGE` in the range of 15–30 minutes, with `SESSION_SAVE_EVERY_REQUEST` so idle time, not time since login, is what matters. The exact interval is a facility decision.
- Log out on browser close if the facility wants it (`SESSION_EXPIRE_AT_BROWSER_CLOSE`).
- Enforce a password policy with Django's password validators: minimum length, and checks against similarity, common passwords, and numeric-only passwords. Document any tighter facility rule in settings.

### Optional 2FA for clinical roles

- `django-otp` (with a TOTP device) is the optional second factor for doctors, nurses, charge nurses, and the matron.
- Leave it documented and hook-ready in the MVP; the local demo may keep it off so seed users can sign in quickly.
- Support staff 2FA is optional; admin 2FA is recommended whenever the project is exposed beyond a local machine.

### Other production expectations

- HTTPS/TLS terminated at the proxy or host, with Django told that the request is secure (`SECURE_PROXY_SSL_HEADER` where a proxy is used).
- Dependency pinning in `requirements.txt` and routine updates for security releases.
- The breach-log and notification process in the PRD should have a documented operational home once the app is deployed.
