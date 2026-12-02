# Implementation plan

Work in four phases. Each phase should end with something runnable or testable. Compliance is not a final phase. The baseline (consent records, role-based access, audit model, secrets handling, and production TLS settings) starts in Phase 1. Phase 4 polishes the audit trail, tests, and hardening.

The planned stack is Django, HTMX, Tailwind, and PostgreSQL (SQLite is acceptable in local development). See [TECH_STACK.md](TECH_STACK.md) and [PRD.md](PRD.md). Application code is not in this repository yet.

## Compliance checklist (cross-cutting, every phase)

Use this list in every phase, not only at the end:

- [ ] Secrets stay in environment variables; `.env` is gitignored; `.env.example` has no real secrets.
- [ ] Production Django security settings remain in place: `SECURE_SSL_REDIRECT`, HSTS, secure cookies, and CSRF.
- [ ] New clinical features respect current ward assignments and the minimum-necessary rule.
- [ ] Support and non-clinical features never expose patient clinical data.
- [ ] Creates and updates to patient data write an append-only audit row (who, what, when, before/after).
- [ ] Patient and clinical records are not hard-deleted.
- [ ] Ending an assignment or deactivating an account revokes access immediately.
- [ ] Onboarding still requires a consent record (purpose, version, timestamp).
- [ ] Automated tests covering access control and audit behaviour still pass.

## Phase 1: Foundation

**Goal:** a runnable Django project with accounts, wards, assignments, consent and audit models, and a production security baseline. No full clinical UI yet.

**Build**

1. Confirm the stack (default: Django 5, templates, HTMX, Tailwind, SQLite in development, PostgreSQL for production) and create the project and apps (`accounts`, `wards`, `patients`, `requests`, `escalations`, `audit`).
2. Add `.env.example`, `requirements.txt`, and production-safe settings: `SECRET_KEY` and database credentials from the environment, `SECURE_SSL_REDIRECT`, HSTS, secure cookies, CSRF, and a session timeout.
3. Implement the custom user, roles and Groups, `Ward`, and `Assignment` (current assignment only grants access).
4. Add the `Consent` record model (purpose, text version, timestamp, recorded-by, given/withdrawn) and an immutable `AuditLog` model, even if the first screens come later.
5. Add a password policy and a reusable `WardAccessRequiredMixin` (or equivalent) with a first unit test.
6. Register models in Django admin for setup only.

**Compliance checklist (Phase 1)**

- [ ] No secrets in the repository; TLS and secure-cookie settings exist for production.
- [ ] Roles and current-assignment checks are modelled, not left for later.
- [ ] Consent and append-only audit models exist, with no hard-delete path on clinical or audit rows.
- [ ] Session timeout and password policy are configured.
- [ ] Deactivating a user or ending an assignment is enough, at the model layer, to deny access.

**Done when:** `migrate` succeeds, an admin user can sign in, and a test user with no assignment is denied ward access in a test.

## Phase 2: Onboarding and clinical records

**Goal:** admit a patient, capture consent, and let assigned clinicians work from the ward dashboard and patient file.

**Build**

1. Implement `Patient` and `PatientRecord`.
2. Build the multi-section onboarding form. Block completion until a consent record is stored (purpose, version, timestamp).
3. Build the ward dashboard (current patients, later filled with open escalations and requests) and the patient detail view (profile, records timeline, add/edit record).
4. Enforce ward-scoped view and edit access in every clinical view. Support staff receive a denied response and no clinical payload.
5. Log every create, update, and clinical view on `Patient` and `PatientRecord` with field-level before/after diffs.
6. Add tests: consent required on onboard; cross-ward access blocked; support staff blocked from clinical views; every record change appears in the audit log.

**Compliance checklist (Phase 2)**

- [ ] Informed consent is recorded for 100% of onboarded patients.
- [ ] Nurses and doctors see only patients in their currently assigned wards.
- [ ] Support staff cannot read clinical data.
- [ ] Every patient or record change, and each clinical view, is in the audit log.
- [ ] No hard deletes on patient data.

**Done when:** a nurse can onboard a patient into their ward, edit a record, and is rejected on a patient in another ward, all covered by tests.

## Phase 3: Requests and escalations

**Goal:** support staff can request materials and help, and nurses can escalate to a peer or a superior, without leaking clinical data.

**Build**

1. Implement `MaterialRequest` and `SupportRequest` with urgency, role routing, assignment to a handler, and status changes (acknowledge, fulfil, reject), preferably with HTMX.
2. Implement `Escalation` (peer or superior, optional patient link, accept/resolve/decline with a note).
3. Add "my requests", role inboxes, and ward dashboard widgets for open requests and escalations.
4. Add a simple notification badge (HTMX polling is enough).
5. Ensure request screens expose operational fields only. A patient link on an escalation must still pass ward access checks before any clinical detail is shown.
6. Test routing, status changes, and the absence of clinical data on support-staff pages.

**Compliance checklist (Phase 3)**

- [ ] Support inboxes and request forms contain no clinical record content.
- [ ] Escalations that mention a patient still respect ward assignment before showing clinical detail.
- [ ] Status changes on requests and escalations are attributable to a user and time.
- [ ] Cross-cutting access and audit tests still pass.

**Done when:** a support user can file and track a request, a store keeper or matron can act on a routed request, and a nurse can raise and resolve an escalation.

## Phase 4: Audit polish, tests, and hardening

**Goal:** finish the audit experience, tighten security, and leave a demo that can be run from the README. Compliance work started in Phase 1; this phase polishes it.

**Build**

1. Add the read-only per-patient audit trail view (doctors, matron, admin).
2. Expand tests for RBAC, consent coverage, audit completeness, request routing, assignment-end revocation, and account deactivation.
3. Add `seed_demo` (two wards, every role, five patients, sample requests and escalations) and print demo credentials only in the local/dev command output, never in committed files.
4. Harden remaining settings: confirm TLS, CSRF, session timeout, backup and at-rest encryption notes for the deployment target, and optional 2FA (`django-otp`) for clinical roles.
5. Document setup, retention configuration, and the incident/breach log process in the README.
6. Final pass on the cross-cutting compliance checklist.

**Compliance checklist (Phase 4)**

- [ ] Audit trail is readable, complete, and not editable in the application.
- [ ] Tests cover consent on every onboarding, blocked cross-ward access, blocked support access to clinical data, audit rows for every record change, and immediate access revocation.
- [ ] Production TLS is enforced in configuration.
- [ ] Retention period is configurable and documented as a facility policy setting.
- [ ] Breach-log and notification steps in the PRD have an operational place in the runbook or README.
- [ ] Optional 2FA for clinical roles is documented, even if it ships disabled in local demo mode.

**Done when:** the demo seeds, the test suite covers the success criteria in [PRD.md](PRD.md), and a new developer can run the project from the README.
