# Product requirements: Hospital Management System MVP

## Overview

This is a hospital management system MVP for a biomedical student's project. It helps a facility capture patient data at admission, let ward-assigned nurses and doctors work from those files, let support staff request materials and help, and let nurses escalate to a peer or a superior.

The planned stack is Django, HTMX, Tailwind, and PostgreSQL. The stack is not locked. See [TECH_STACK.md](TECH_STACK.md) and the implementation plan in [PLAN.md](PLAN.md). The Antigravity scaffold prompt is in [ANTIGRAVITY_PROMPT.md](ANTIGRAVITY_PROMPT.md).

## Goals

- Replace paper-first onboarding with a structured digital patient record.
- Restrict clinical viewing and editing to staff currently assigned to the patient's ward.
- Give support and non-clinical staff a clear channel for material and support requests, without opening clinical files to them.
- Let a nurse request help from a peer on the ward or escalate to a superior, with status tracking.
- Build privacy, consent, access control, audit logging, and security into the product from the first phase, not as a late add-on.

## Users and roles

| Role | Access summary |
| --- | --- |
| Doctor | View and edit patients and records in currently assigned wards. |
| Nurse | Same ward-scoped clinical access; can raise peer or superior escalations. |
| Charge nurse / matron | Ward or facility clinical access as assigned; act on escalations and requests routed to their role; matron can view audit trails. |
| Support staff (porters, cleaners, store/pharmacy, lab assistants, and similar non-clinical roles) | Create and track their own material and support requests. No access to patient clinical data. |
| Store keeper | Act on material requests routed to the store role. No clinical data. |
| Admin | Manage wards, staff, and assignments; view audit trails. Not a substitute for clinical care. |

Only a current assignment (no end date, or an end date in the future) grants ward access. A deactivated account has no access.

## Scope

### In scope

1. Digital patient data capture during onboarding: demographics, next of kin, allergies, medical history, presenting complaint, vitals, assigned ward, and informed consent.
2. Ward-based access: nurses and doctors assigned to a ward can view and edit files of patients in that ward only.
3. Support and non-active staff can submit material and support requests, routed by role to the right handler.
4. Nurses can request support from peer nurses or superiors through the platform.

### Out of scope for the MVP

- Billing, payments, insurance claims, and inventory stock control beyond request tickets
- Laboratory, radiology, or pharmacy dispensing integrations
- External APIs, national identifier lookups, or health-information exchanges
- WebSockets or real-time chat (HTMX polling is enough for notification badges)
- A full legal or compliance certification programme

## Functional requirements

- A unique hospital number is generated at onboarding.
- Onboarding is a validated, multi-section form. It cannot complete unless an informed consent record is captured (purpose stated, consent version, timestamp, and who recorded it).
- The ward dashboard lists current patients, open escalations, and open requests for that ward.
- The patient file shows the profile, a records timeline, a way to add or edit a record, and a link to the audit trail.
- Material and support requests have urgency, status (open, acknowledged, fulfilled, rejected), and a role-based inbox.
- Escalations can target a peer or a superior, and the target can accept, resolve, or decline with a note.
- Django admin is registered for operational models, but admin use is not a bypass for ward access rules on clinical views.

## Constraints

- Secrets, database passwords, and similar credentials live only in environment variables, never in source control.
- Production traffic is served over HTTPS/TLS. `SECURE_SSL_REDIRECT` and related Django security settings are required in production.
- Access follows the minimum-necessary rule: clinical staff see only patients in wards they are currently assigned to; support staff never see clinical data.
- Patient records are never hard-deleted. Changes are retained in an immutable, append-only audit trail.
- The data retention period is configurable and must be set with the facility's records policy before production use.
- Access is revoked immediately when an assignment ends or a staff account is deactivated.
- This is an academic MVP. It is not a certified electronic medical record and is not legal advice.

## Success criteria

- A staff member in each role can complete their primary path on the demo seed data: onboard a patient, work a ward list, file a request, or raise and resolve an escalation.
- Informed consent is recorded for 100% of onboarded patients, including purpose, consent version, and timestamp.
- Cross-ward clinical access is blocked, with automated tests proving a nurse cannot open a patient in a ward they are not assigned to.
- Support staff cannot view or edit patient clinical records, with tests covering this case.
- Every create or update on a patient or patient record appears in the audit log, with actor, action, timestamp, and before/after field values.
- TLS is enforced in the production configuration, and secrets are not committed to the repository.
- When an assignment ends or an account is deactivated, that person can no longer open the previously accessible patient files.
- A `seed_demo` command creates two wards, a user for every role, sample patients, and sample requests and escalations.

## Medical and Data Compliance

This section is an MVP design guide. It is not legal advice, a certification, or a substitute for the facility's own policies or counsel.

### Patient data privacy and informed consent

- At onboarding, the system captures an informed consent record before the patient file is created.
- Each consent record stores at least: the purpose of processing, stated in plain language; the consent text version; a timestamp; the person who recorded it; and whether consent was given.
- Consent is affirmative (no pre-ticked box). Silence is not treated as consent.
- The stated purpose should cover care and operational use of the record in the facility. Any later use outside that purpose (for example research or sharing beyond the care team) needs a separate, specific consent or another lawful basis.
- The interface should make it possible to record a withdrawal of consent and the time it was recorded. Withdrawal does not by itself erase historical care records; retention and any restriction of further use follow the facility's records policy and applicable law.

### Role-based minimum-necessary access

- Nurses and doctors can view and edit only patients in wards to which they have a current assignment.
- Staff with no current assignment to a ward cannot see that ward's patients.
- Support and other non-clinical staff have no access to patient clinical data. Their tools are limited to requests and request status.
- Handlers (store keeper, matron, admin) see only the requests and operational fields routed to their role, not the clinical chart, unless their role and assignment already grant that clinical access.
- Admin functions for staff and ward management do not relax these rules on clinical screens.

### Immutable, append-only audit trails

- Every change to a patient or patient record is written to an append-only audit log: who, what, when, and before/after values per field.
- Views of a patient record by clinical staff are also logged.
- Audit rows are not edited or hard-deleted in the application. Patient records themselves are not hard-deleted.
- A read-only audit trail is available per patient to doctors, the matron, and admin.

### Data retention and access revocation

- A configurable retention period is stored in application settings and must be agreed with the facility's records policy before production use. The MVP does not invent a legal retention period.
- When an assignment ends, ward access from that assignment is revoked immediately.
- When a staff account is deactivated, all access is revoked immediately.
- The facility should review access periodically (for example, when rosters change and at a planned interval) to confirm assignments and accounts are still correct.

### Encryption

- In transit: HTTPS/TLS in production, with Django SSL redirect, HSTS, and secure cookies.
- At rest: the database and its volume are encrypted, using disk/volume encryption or a managed PostgreSQL provider that encrypts storage. Backups are encrypted.
- Secrets (keys, database credentials) are kept in environment variables or a secret manager, not in the repository or templates.

### Breach handling basics

The MVP should make the following operationally possible, and the facility must have a written incident process before production use:

- Detect and contain the incident (revoke access, rotate secrets, take an affected service offline if needed).
- Record the facts, effects, and remedial steps in a breach log that can be reviewed later.
- Notify the facility's data protection contact immediately.
- Under the Nigeria Data Protection Act 2023, a data controller must notify the Nigeria Data Protection Commission within 72 hours of becoming aware of a breach that is likely to risk individuals' rights and freedoms, describing the nature of the breach and, where feasible, the categories and approximate numbers of people and records involved. If the breach is likely to result in a high risk to a person, the controller must also inform that person immediately, in plain language, including practical steps they can take. If direct notice is not feasible, a public notice in widely used media may be used. Notifications should name a contact, describe likely consequences, and describe measures taken or planned. Processors must notify the controller that engaged them. Records of breaches and remedies must be kept. Further information may be provided in phases without undue delay.
- Encryption and other protective measures can reduce risk and should be taken into account when assessing harm, but they do not replace the duty to assess and, where required, notify.

### Legal alignment (Nigeria)

The primary legislation is the **Nigeria Data Protection Act 2023 (NDPA)**, enforced by the **Nigeria Data Protection Commission (NDPC)**. The **Nigeria Data Protection Regulation 2019 (NDPR)** was the earlier framework and was initially retained alongside the Act. In 2025 the Commission issued the **NDPA General Application and Implementation Directive (GAID)**, which now guides how the Commission interprets and applies the Act.

The NDPA treats **health status as sensitive personal data**. As a product rule, this MVP captures explicit, informed consent at onboarding, with a recorded purpose, version, and timestamp. Consent under the Act is one lawful basis for processing, and it must be freely given, specific, informed, and affirmative. The Act also recognises other bases that can apply to care, including processing for medical care carried out by or under a professional who owes a duty of confidentiality, and processing to protect a person's vital interests where they cannot give consent. The onboarding consent record is therefore a transparency and accountability control. It is not a claim that consent is the only lawful basis, and it is not a reason to delete a clinical record the moment consent is withdrawn.

Related duties that should shape the build include fairness, lawfulness and transparency; collecting data for specified, explicit and legitimate purposes; keeping data adequate, relevant and limited to the minimum necessary; retaining it no longer than needed for those purposes; keeping it accurate; and protecting it against unauthorised access, loss, or other breach.

The **National Health Act 2014** may also apply to health records in Nigeria. The facility should confirm how that statute, the NDPA, and its own records policy work together. This document does not attempt to list every duty under those laws.

### HIPAA-equivalent principles (future international scaling)

This project is designed first for a Nigerian facility. If it is later used in a context where the United States HIPAA rules matter, the same product should already lean on equivalent principles: the Privacy Rule (limit use and disclosure of protected health information), the Security Rule (administrative, physical, and technical safeguards), the Breach Notification Rule (assess and notify after a breach), and the minimum necessary standard. Mapping this MVP to a full HIPAA programme is out of scope and would need a separate review.

### Disclaimer

This is an MVP design guide for a student project, not legal advice. Before production use, the facility should set retention, consent wording, and incident response with its records policy and, where needed, a qualified advisor.
