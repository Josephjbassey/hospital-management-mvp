# WardCare HMS — IT Project Defense Slide Deck & Role Q&A

---

## Slide 1: Title & Project Overview
- **Project:** WardCare HMS — Hospital Management System MVP
- **Domain:** Healthcare Operations, Clinical Ward Access Control & NDPA-Aligned Data Governance
- **Stack:** Python 3.12+ · Django 5 · Django Templates · HTMX · Tailwind CSS · SQLite (Dev) / PostgreSQL (Prod)
- **Core Goal:** Replace paper-first hospital workflows with ward-scoped clinical records, role-routed operational support, nurse escalations, and an immutable audit trail.

---

## Slide 2: Problem Statement & Objectives
- **Problems Solved:**
  1. Paper admission folders lead to missing vitals, illegible notes, and unverified consent.
  2. Unrestricted hospital databases allow non-clinical or off-ward staff to view sensitive patient charts.
  3. Equipment/supply requests and nurse escalations rely on verbal handoffs with no status tracking.
- **Objectives:**
  - Capture digital admission records with **mandatory affirmative consent**.
  - Enforce **ward-scoped RBAC** via time-bounded staff assignments.
  - Separate **operational requests** from clinical data (zero clinical leakage).
  - Record **every create, update, and clinical view** in an append-only audit log.

---

## Slide 3: System Architecture & Database Design
- **6 Modular Django Apps (`apps/`):**
  - `accounts` — Custom `User` (`role`, `department`, `staff_id`, `is_active_duty`), Django `Group` sync, `seed_demo`.
  - `wards` — `Ward`, time-bounded `Assignment`, `ClinicalRoleRequiredMixin`, `WardAccessRequiredMixin`.
  - `patients` — `Patient` (`HMS-YYYY-NNNN`), `Consent`, `PatientRecord` (non-deletable).
  - `requests` — `MaterialRequest` & `SupportRequest` (operational fields only).
  - `escalations` — `Escalation` (peer/superior) & 30s HTMX notification badge.
  - `audit` — Append-only `AuditLog` with JSON before/after diffs.

---

## Slide 4: End-to-End Multi-Role Workflow
1. **Admin** creates staff accounts by department and assigns clinicians to wards (`Assignment`).
2. **Ward Nurse** onboards a patient with demographics, baseline vitals, and **affirmative consent**.
3. **Doctor & Nurse** collaborate on one shared clinical timeline strictly within their assigned ward.
4. **Nurse** raises an **Escalation** to a Peer, Charge Nurse, Matron, or Doctor; target responds inline via HTMX.
5. **Support Staff** submit `MaterialRequest` / `SupportRequest` tickets routed to **Store Keeper**, **Matron**, or **Admin**.
6. **Doctor / Matron / Admin** inspect the read-only **Audit Trail** for full accountability.

---

## Slide 5: Department & Role Matrix (Demo Accounts)

| Role | Department | Demo Username | Primary Workspace | Clinical Access? | Audit Access? |
| --- | --- | --- | --- | --- | --- |
| **Doctor** | Internal Medicine | `dr_ada` | Ward Dashboard | Assigned wards only | Assigned wards |
| **Nurse** | Nursing (Medical) | `nurse_joy` | Ward Dashboard | Assigned wards only | No |
| **Charge Nurse** | Nursing Supervision | `charge_ibrahim` | Ward & Escalations | Assigned wards only | No |
| **Matron** | Nursing Admin | `matron_grace` | Ward, Inbox & Audit | Assigned wards only | Facility-wide |
| **Support Staff** | Biomedical & Facility | `porter_sam` | My Requests | **Blocked (403)** | No |
| **Store Keeper** | Central Medical Store | `store_kemi` | Role Inbox | **Blocked (403)** | No |
| **Admin** | Hospital IT & Admin | `admin_tunde` | Admin Overview | **Blocked on clinical views** | Facility-wide |

---

## Slide 6: Security, Privacy & NDPA 2023 Compliance
- **Minimum-Necessary Access:** `WardAccessRequiredMixin` verifies `is_active`, `is_clinical()`, and `Assignment.objects.current()` on every request.
- **Immediate Revocation:** Ending an assignment (`end_date` in the past) or setting `is_active=False` revokes access on the next request.
- **No Hard Deletes:** `Patient.delete()`, `Consent.delete()`, `PatientRecord.delete()`, and `AuditLog.delete()` raise `PermissionError`.
- **Workstation & Transport Security:** 30-minute idle session timeout (`SESSION_SAVE_EVERY_REQUEST=True`), 12-char password policy, TLS/HSTS/Secure HttpOnly cookies in `config/settings/prod.py`, and hook-ready `django-otp` 2FA (`ENABLE_2FA`).

---

## Slide 7: Lecturer Q&A — Clinical Roles (Nurse, Doctor, Charge Nurse, Matron)

- **Q1 (Nurse): How do you prevent a nurse from admitting a patient without informed consent?**
  - *A:* `PatientOnboardingForm` defines `consent_given = BooleanField(required=True)` with no pre-checked default. The server rejects submission if unchecked and wraps `Patient`, `Consent`, `PatientRecord`, and `AuditLog` creation inside `transaction.atomic()`.
- **Q2 (Doctor): What stops a doctor from opening a patient file in another ward?**
  - *A:* Every clinical view inherits `WardAccessRequiredMixin`, which queries `Assignment.objects.current()` for `request.user`. If the patient's `current_ward_id` is not in the doctor's active assignments—even if they were assigned yesterday—Django raises `403 PermissionDenied`.
- **Q3 (Doctor/Nurse): What happens to access when a patient is transferred to another ward?**
  - *A:* `PatientTransferView` updates `current_ward` and logs the before/after diff in `AuditLog`. Clinicians in the old ward immediately lose access; clinicians in the destination ward gain access.
- **Q4 (Charge Nurse / Matron): How do escalations work without WebSockets?**
  - *A:* Escalation actions (`Accept`, `Resolve`, `Decline`) use HTMX `hx-post` to swap the table row inline, and the header badge polls `/escalations/badge/` every 30 seconds via `hx-trigger="load, every 30s"`.

---

## Slide 8: Lecturer Q&A — Support, Store Keeper & Admin Roles

- **Q5 (Support Staff / Biomedical Tech): Can support staff see patient diagnoses when handling ward equipment or portering requests?**
  - *A:* No. `MaterialRequest` and `SupportRequest` store only operational fields (`ward`, `category`, `items`, `quantity`, `description`, `urgency`). Support roles fail `ClinicalRoleRequiredMixin` with `403 PermissionDenied` on all `/patients/` and `/escalations/` routes.
- **Q6 (Store Keeper): How are requests routed to the right handler?**
  - *A:* Each ticket carries a `routed_to_role` field (`STORE_KEEPER`, `MATRON`, `ADMIN`, or `SUPPORT_STAFF`). `RoleInboxView` filters by `request.user.role`, and `BaseRequestActionView` rejects anyone whose role does not match `routed_to_role` (except `ADMIN`).
- **Q7 (Admin): Can an Admin or Superuser view patient charts directly in the clinical app?**
  - *A:* No. Per our minimum-necessary rule, `ADMIN` is not in `CLINICAL_ROLES` and is blocked from clinical views unless explicitly assigned as a clinician. Admin manages accounts, wards, assignments, and oversees the read-only audit log.

---

## Slide 9: Lecturer Q&A — Architecture, Database & Testing

- **Q8: Why Django + HTMX instead of React + DRF?**
  - *A:* Healthcare forms and audit trails benefit from server-rendered templates where permissions are enforced before HTML is ever rendered. HTMX gives us inline row updates and 30s alert polling without maintaining a separate SPA codebase.
- **Q9: How do you prove the RBAC and audit rules actually work?**
  - *A:* Our `pytest` suite (`13 automated tests`) proves cross-ward 403 blocking, support-staff 403 blocking, immediate revocation when an assignment ends or user is deactivated, mandatory consent on onboarding, consent withdrawal preserving care records, before/after `AuditLog` diffs, and `AuditLog` immutability.
- **Q10: How is it deployed to Render?**
  - *A:* Configured via `render.yaml`, `build.sh`, `Procfile` (`gunicorn`), `WhiteNoise` for static files, and `config/settings/prod.py` reading `DATABASE_URL` and `RENDER_EXTERNAL_HOSTNAME`.
