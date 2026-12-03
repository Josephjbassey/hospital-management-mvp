# WardCare HMS — In-Depth IT Project Defense Slide Deck

---

## Slide 1: Title & Executive Summary
- **Project:** WardCare HMS — Compliance-First Hospital Management System MVP
- **Domain:** Clinical Ward Operations, Biomedical Equipment Support & NDPA-Aligned Data Governance
- **Stack:** Python 3.12+ · Django 5.2 · Django Templates · HTMX · Tailwind CSS · PostgreSQL (Prod) / SQLite (Dev)
- **Core Value:** Replaces fragmented paper workflows with ward-scoped clinical records, zero-leakage biomedical & store support, real-time nurse escalations, and an immutable audit trail.

---

## Slide 2: Problem Statement & Gap Analysis
- **Operational Gaps in Small/Mid-Sized Clinics:**
  1. **Paper Admission Folders:** Lost charts, illegible vitals, and unrecorded or verbal-only patient consent.
  2. **Over-Permissive Systems:** Staff outside a ward—or non-clinical staff—can browse sensitive patient diagnoses.
  3. **Untracked Equipment & Supplies:** Faulty infusion pumps, overdue calibrations, and reagent stockouts rely on informal phone calls.
  4. **Silent Edits:** Traditional CRUD apps allow updates or deletes with no before/after accountability.
- **Comparison:** Open-source EMRs (OpenMRS, CARE) focus heavily on clinical billing/consults but rarely include ward-scoped RBAC paired with biomedical equipment calibration & store-threshold inboxes out of the box.

---

## Slide 3: System Objectives & Scope
- **In Scope (Implemented & Tested):**
  1. **Digital Onboarding:** Multi-section admission form with auto-generated `HMS-YYYY-NNNN` and mandatory affirmative consent.
  2. **Ward-Scoped Clinical Access:** Time-bounded `Assignment`s govern every clinical view and edit.
  3. **Biomedical & Support Layer:** `Equipment` registry, calibration overdue alerts, QR asset tags, `SupportRequest` / `MaterialRequest` role inboxes, and `InventoryItem` low-stock thresholds.
  4. **Nurse Escalations:** Peer & superior (`CHARGE_NURSE`, `MATRON`, `DOCTOR`) workflow with 30s HTMX alert polling.
  5. **Immutable Audit Trail:** Append-only `AuditLog` covering `CREATE`, `UPDATE` (before/after JSON diffs), and clinical `VIEW`s—including Django Admin edits.

---

## Slide 4: System Architecture (6 Modular Apps)
- **`apps.accounts`:** Custom `User` (`role`, `department`, `staff_id`, `is_active_duty`), automatic Django `Group` sync signal, role-aware dashboard redirect, `seed_demo`.
- **`apps.wards`:** `Ward`, `Assignment` (`AssignmentQuerySet.current()`), `ClinicalRoleRequiredMixin`, `WardAccessRequiredMixin`, `AuditViewerRequiredMixin`.
- **`apps.patients`:** `Patient`, `Consent`, `PatientRecord`, ward dashboard (with search/filter & mobile cards), onboarding, transfer, wristband lookup.
- **`apps.requests`:** `Equipment`, `InventoryItem`, `MaterialRequest`, `SupportRequest`, role inboxes, QR equipment detail.
- **`apps.escalations`:** `Escalation` (peer/superior), HTMX row actions, 30s polled notification badge.
- **`apps.audit`:** Append-only `AuditLog`, diff engine (`compute_field_diff`), read-only patient & facility audit views.

---

## Slide 5: Database Schema & Relationships (12 Models)
- **Identity & Access:** `User` (1) ──< `Assignment` >── (1) `Ward`
- **Clinical Core (Non-Deletable):**
  - `Ward` (1) ──< `Patient` (1) ──< `Consent`
  - `Patient` (1) ──< `PatientRecord` (`VITALS`, `NOTE`, `MEDICATION`, `DIAGNOSIS`)
- **Operations & Biomedical (Zero Clinical Payload):**
  - `Ward` (1) ──< `Equipment` (1) ──< `SupportRequest`
  - `InventoryItem` (1) ──< `MaterialRequest`
- **Escalations & Accountability:**
  - `Escalation` (links `raised_by`, `ward`, optional `patient`, `target_role` / `target_user`)
  - `AuditLog` (`actor`, `action`, `model_name`, `object_id`, `patient_id`, `changes` JSON, `timestamp`, `ip_address`)

---

## Slide 6: Role-Based Access Control (RBAC) & Revocation Mechanics
- **8 Department Roles:**
  - *Clinical:* `DOCTOR`, `NURSE`, `CHARGE_NURSE`, `MATRON`
  - *Non-Clinical / Support:* `SUPPORT_STAFF`, `BIOMED_TECH`, `STORE_KEEPER`
  - *Governance:* `ADMIN`
- **How `WardAccessRequiredMixin` Works on Every Request:**
  1. Verifies `user.is_authenticated` and `user.is_active`.
  2. Verifies `user.is_clinical()` (`403 PermissionDenied` for `SUPPORT_STAFF`, `BIOMED_TECH`, `STORE_KEEPER`, `ADMIN`).
  3. Queries `Assignment.objects.current()` (`start_date <= today` and `end_date is None or end_date >= today`).
  4. Rejects with styled `403.html` if target `ward_id` is not in active assignments.
- **Immediate Revocation:** Ending an assignment or deactivating an account takes effect on the very next HTTP request.

---

## Slide 7: NDPA 2023 Compliance & Data Governance
- **Sensitive Health Data:** Nigeria Data Protection Act 2023 classifies health status as sensitive personal data.
- **Affirmative Consent:** `Consent` stores plain-language `purpose`, `consent_version` (`v1.0`), `recorded_by`, and `recorded_at`. Pre-ticked boxes are forbidden.
- **Consent Withdrawal:** Recorded via confirmation-gated `ConsentWithdrawView` (`withdrawn_at`, `withdrawn_by`, `withdrawal_reason`) while preserving historical clinical records per `DATA_RETENTION_DAYS`.
- **Immutability:** `Patient`, `Consent`, `PatientRecord`, and `AuditLog` override `delete()` to raise `PermissionError`; `AuditLog.save()` blocks updates.
- **Django Admin Loophole Closed:** `PatientAdmin`, `ConsentAdmin`, and `PatientRecordAdmin` override `save_model()` to write `AuditLog` diffs even for console edits.

---

## Slide 8: Clinical Workflow Deep-Dive
1. **Onboarding:** Nurse fills 4-section form (Demographics, NOK, Clinical/Vitals, Consent) inside `transaction.atomic()` → generates `HMS-YYYY-NNNN`.
2. **Ward Dashboard:** Displays only assigned-ward patients with live search (`q`) and status filter, plus responsive mobile cards (`md:hidden`).
3. **Patient File & Timeline:** Logs `VIEW` in `AuditLog` on open; clinicians add/edit `PatientRecord`s with field-level before/after diffs.
4. **Ward Transfer:** `PatientTransferView` moves `current_ward` to destination ward, logs diff, and immediately revokes old-ward access.
5. **Wristband Lookup:** `/patients/lookup/?code=HMS-YYYY-NNNN` jumps to chart only if clinician is assigned to that patient's ward (`403` otherwise).

---

## Slide 9: Biomedical Technology & Store Operations Deep-Dive
- **Equipment Registry (`/requests/equipment/`):** Tracks ward devices (`BME-GMW-001` Patient Monitor, `BME-GMW-002` Infusion Pump, `BME-SW-001` Centrifuge, `BME-SW-002` Autoclave) by `asset_tag`, serial, manufacturer, and calibration due date.
- **Overdue Calibration Alerts:** `is_calibration_overdue` highlights devices past `next_calibration_due`.
- **2-Tap QR Fault Reporting:** Device QR label links to `/requests/equipment/<asset_tag>/`; "Flag Fault" pre-fills `SupportRequest` routed to `BIOMED_TECH` (`biomed_samira`) with `downtime_status`. Critical faults auto-mark the device `UNDER_REPAIR`.
- **Lab & Store Inventory Thresholds:** `InventoryItem` flags `LOW STOCK` when `quantity_on_hand <= reorder_threshold` (e.g. `IV Cannula 18G`, `SpO2 Sensor Cable`, `Malaria RDT Reagent Kit`).

---

## Slide 10: Verification, Testing & Production Hardening
- **Automated Test Suite (`16 passed` via `pytest`):**
  - `test_phase1_foundation.py` — Group sync, assignment date/deactivation revocation, `AuditLog` immutability.
  - `test_phase2_patients.py` — Mandatory consent, cross-ward/support `403`, record diffs, ward transfer revocation, consent withdrawal.
  - `test_phase3_workflows.py` — Request routing, HTMX inbox actions, escalations, notification badge.
  - `test_phase4_audit_and_seed.py` — `seed_demo` idempotency, audit trail RBAC, Django Admin audit logging, `prod.py` TLS checks.
  - `test_phase5_biomed.py` — `BIOMED_TECH` 403 isolation, overdue calibration, equipment ticket resolution, wristband lookup, low-stock thresholds.
- **Production Settings (`config/settings/prod.py`):** `DEBUG=False`, `SECURE_SSL_REDIRECT`, HSTS (1 year), `Secure` + `HttpOnly` cookies, 30-min idle session timeout, `WhiteNoise` static serving, `gunicorn`.

---

## Slide 11: Deployment, Cost Estimate & Post-MVP Roadmap
- **Render Hosting:** `render.yaml` + `build.sh` + `Procfile` (`gunicorn`) + PostgreSQL (`DATABASE_URL`).
- **Estimated Production Cost:** ~$60–$160/month (cloud VM + managed encrypted PostgreSQL + domain/monitoring) or ~$600–$1,200 one-time for an on-prem ward mini-server.
- **Post-MVP Roadmap:**
  1. **OCR Paper Migration Pipeline:** Scan → Extract (Tesseract / Textract) → Human Review pre-filling `PatientOnboardingForm` + mandatory consent.
  2. **Mobile PWA:** `manifest.json` + service worker for "Add to Home Screen" and camera QR scanning.
  3. **TOTP 2FA UI:** Activate `ENABLE_2FA=True` (`django-otp`) for clinical and admin accounts.

---

## Slide 12: Comprehensive Lecturer Q&A
- **Q1 (Clinical Privacy):** *How do you guarantee a nurse or doctor cannot view another ward's patient?*
  - `WardAccessRequiredMixin` runs on every clinical view and checks `Assignment.objects.current()` against `patient.current_ward_id`. Ended assignments or deactivated accounts fail immediately with `403`.
- **Q2 (Admin Loophole):** *What if an Admin edits a patient record in `/admin/`?*
  - `PatientAdmin`, `ConsentAdmin`, and `PatientRecordAdmin` override `save_model()` to compute field diffs and write `AuditLog` entries, and `has_delete_permission` is `False`.
- **Q3 (Biomedical Engineering):** *How does the biomedical technician interact without seeing patient data?*
  - `BIOMED_TECH` is in `SUPPORT_ROLES` (`is_clinical() == False`), so `/patients/` returns `403`, while `/requests/equipment/` and `/requests/inbox/` expose only asset tags, calibration dates, downtime status, and repair notes.
- **Q4 (NDPA 2023):** *Does withdrawing consent delete the medical record?*
  - No. `ConsentWithdrawView` records `withdrawn_at`, `withdrawn_by`, and `withdrawal_reason` in an atomic audited update while preserving historical care records per facility retention policy.
- **Q5 (Scalability & Mobile):** *How does this work on nurses' phones?*
  - Responsive Tailwind cards (`md:hidden`) and mobile nav work in any mobile browser today, and can be packaged as an installable PWA for camera QR scanning.
