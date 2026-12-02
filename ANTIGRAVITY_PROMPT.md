# Antigravity scaffold prompt

```text
You are scaffolding a minimal but runnable MVP of a Hospital Management System for a biomedical student's project. Do not over-engineer. Plan first, then build in small verified steps.

## Scope (must-haves only)
1. Digital patient onboarding: capture patient data at admission (demographics, next of kin, allergies, medical history, presenting complaint, vitals, assigned ward).
2. Ward-based clinical access: nurses and doctors assigned to a ward can view and edit the files of patients in that ward only. Staff not assigned to the ward cannot see those patients.
3. Support/non-clinical staff communication: non-active or support staff (porters, cleaners, store/pharmacy, lab assistants, admin) can submit MaterialRequests (items, quantity, urgency) and SupportRequests (help needed), routed by role to the right handler (e.g. store keeper, matron, admin).
4. Nurse escalation: a nurse can request help from a peer nurse on the ward or escalate to a superior (charge nurse, matron, doctor) through the platform, with status tracking.

## Step 1: Propose the stack
The team is leaning toward Django but it is not locked. Propose a stack with a short justification (3-5 bullets), comparing Django against one alternative at most. Default recommendation if no strong reason otherwise: Django 5 + Django templates + HTMX for light interactivity + Tailwind (CDN is fine for MVP) + SQLite for dev / PostgreSQL for prod. Use Django's built-in auth, Groups and permissions. Wait for my confirmation before writing code.

## Step 2: Data models
Define these models with key fields, relationships, and constraints:
- User (custom AbstractUser): role (DOCTOR, NURSE, CHARGE_NURSE, MATRON, SUPPORT_STAFF, STORE_KEEPER, ADMIN), staff_id, phone, is_active_duty.
- Ward: name, code, ward_type, capacity, head_nurse (FK User).
- Assignment: staff (FK User), ward (FK Ward), start_date, end_date (nullable), shift. Only current assignments grant access.
- Patient: hospital_number (unique, auto-generated), names, date_of_birth, sex, phone, address, next_of_kin_name, next_of_kin_phone, blood_group, genotype, allergies, current_ward (FK Ward), admission_date, discharge_date, status (ADMITTED, DISCHARGED, TRANSFERRED), created_by.
- PatientRecord: patient (FK), record_type (VITALS, NOTE, MEDICATION, DIAGNOSIS), content/structured fields, author (FK User), created_at, updated_at.
- AuditLog: actor, action (CREATE, UPDATE, VIEW, DELETE), model_name, object_id, changes (JSON with before/after per field), timestamp, ip_address. Patient records are never hard-deleted.
- MaterialRequest: requester, ward, items (text or line items), quantity, urgency (LOW, NORMAL, URGENT), routed_to_role, assigned_to (nullable), status (OPEN, ACKNOWLEDGED, FULFILLED, REJECTED), timestamps.
- SupportRequest: requester, ward, category, description, urgency, routed_to_role, assigned_to, status, timestamps.
- Escalation: raised_by (nurse), patient (nullable FK), ward, target_type (PEER, SUPERIOR), target_user (nullable), target_role, reason, urgency, status (OPEN, ACCEPTED, RESOLVED, DECLINED), response_note, timestamps.

## Step 3: Role-based access control
- Use Groups per role plus object-level checks in a reusable mixin/decorator (e.g. WardAccessRequiredMixin) that checks for a current Assignment to the patient's ward.
- Doctors and nurses: view/edit patients and records in their assigned wards only.
- Support staff: no access to patient clinical data; can create and track their own Material/Support requests.
- Store keeper / matron / admin: see and act on requests routed to their role.
- Admin: manage wards, staff, assignments.
- Write tests proving a nurse cannot open a patient in a ward they are not assigned to.

## Step 4: Audit logging
- Log every create/update on Patient and PatientRecord with field-level before/after diffs (signals or a model mixin; django-simple-history is acceptable if you justify it).
- Log record views by clinical staff.
- Add a read-only audit trail view per patient, visible to doctors, matron and admin.

## Step 5: Core views and templates
- Login/logout and a role-aware dashboard redirect.
- Patient onboarding form (multi-section, validated) that creates the Patient and assigns a ward.
- Ward dashboard: list of current patients, open escalations, and open requests for that ward.
- Patient detail: profile, records timeline, add/edit record, audit trail link.
- Request workflows: create MaterialRequest/SupportRequest, "my requests" list, role inbox for handlers with acknowledge/fulfil/reject actions (HTMX for status updates).
- Escalation: raise to peer or superior, inbox for targets, accept/resolve with a note.
- Simple in-app notification badge (polling with HTMX is fine; no websockets in the MVP).
- Django admin registered for all models.

## Step 6: Keep it runnable
- Seed command (python manage.py seed_demo) creating 2 wards, users for every role (print demo credentials), 5 patients, and sample requests/escalations.
- .env.example, requirements.txt, README with setup and run steps.
- Basic tests for RBAC, audit logging, and request routing.
- No payments, billing, lab integrations, or external APIs in the MVP.

## Output I want from you first
1. The proposed stack with justification.
2. The full project structure (apps and key files), e.g. accounts, wards, patients, requests, escalations, audit.
3. Key model fields for every model above.
4. A numbered step-by-step build order, each step small and ending with something I can run or test.
Then stop and wait for my go-ahead before generating code.
```
