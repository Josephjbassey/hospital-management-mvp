# WardCare HMS — System Flowcharts & Pseudocode

This document provides the **flowcharts** and **pseudocode** for every core workflow in WardCare HMS, mapped directly to the implemented Django modules.

---

## 1. System-Wide Role & Data Isolation Architecture

```mermaid
flowchart TD
    U["Authenticated User (role, department, is_active)"] --> D{"dashboard_redirect()"}
    D -->|"Clinical (DOCTOR, NURSE, CHARGE_NURSE, MATRON)"| WD["Ward Dashboard (/patients/ward/)"]
    D -->|"STORE_KEEPER"| RI["Role Inbox (/requests/inbox/)"]
    D -->|"SUPPORT_STAFF"| MR["My Requests (/requests/my/)"]
    D -->|"ADMIN"| AD["Admin Overview (/accounts/dashboard/)"]

    WD -->|"WardAccessRequiredMixin"| PF["Patient File & Records"]
    MR -->|"403 Blocked on Clinical Routes"| WD
    PF -->|"Every CREATE / UPDATE / VIEW"| AL["Append-Only AuditLog"]
```

---

## 2. Patient Onboarding & Mandatory Consent Flowchart

```mermaid
flowchart TD
    S(["Start Onboarding (/patients/onboard/)"]) --> C1{"User is active & clinical?"}
    C1 -- "No" --> E403["403 PermissionDenied"]
    C1 -- "Yes" --> F["Fill Demographics, NOK, Vitals, Ward"]
    F --> C2{"Selected Ward in user's current Assignments?"}
    C2 -- "No" --> E403
    C2 -- "Yes" --> C3{"Affirmative Consent checkbox ticked?"}
    C3 -- "No" --> ERR["Validation Error: Consent required"]
    C3 -- "Yes" --> TX["Atomic DB Transaction"]
    TX --> P["Generate HMS-YYYY-NNNN & Save Patient"]
    P --> CON["Create Consent (purpose, v1.0, actor, timestamp)"]
    CON --> VIT["Create Initial VITALS PatientRecord"]
    VIT --> AUD["Write AuditLog CREATE entries"]
    AUD --> END(["Redirect to Patient Detail"])
```

### Pseudocode: `onboard_patient(request, form)`

```text
ALGORITHM OnboardPatient(request, form):
    IF NOT request.user.is_authenticated OR NOT request.user.is_active:
        RAISE PermissionDenied
    IF NOT request.user.is_clinical():
        RAISE PermissionDenied

    ward <- form.cleaned_data["current_ward"]
    IF ward.id NOT IN GetCurrentWardIDs(request.user):
        RAISE PermissionDenied("Not assigned to selected ward")

    IF form.cleaned_data["consent_given"] IS NOT TRUE:
        RETURN FormValidationError("Affirmative informed consent required")

    BEGIN ATOMIC TRANSACTION:
        patient <- SavePatient(form, created_by=request.user)
        patient.hospital_number <- GenerateSequentialID("HMS", CurrentYear())

        consent <- CreateConsent(
            patient=patient,
            purpose=form.cleaned_data["consent_purpose"],
            version=form.cleaned_data["consent_version"],
            given=TRUE,
            recorded_by=request.user
        )

        LogAuditEvent(actor=request.user, action="CREATE", instance=patient)
        LogAuditEvent(actor=request.user, action="CREATE", instance=consent)

        IF AnyVitalsProvided(form):
            record <- CreatePatientRecord(patient=patient, type="VITALS", author=request.user)
            LogAuditEvent(actor=request.user, action="CREATE", instance=record)
    COMMIT TRANSACTION

    REDIRECT TO PatientDetail(patient.id)
```

---

## 3. Ward-Scoped Clinical Access Control (`WardAccessRequiredMixin`)

```mermaid
flowchart TD
    R(["HTTP Request to Clinical View"]) --> A{"Authenticated?"}
    A -- "No" --> L["Redirect to Login"]
    A -- "Yes" --> B{"user.is_active AND user.is_clinical()?"}
    B -- "No" --> D403["403 PermissionDenied (Blocks Support & Deactivated)"]
    B -- "Yes" --> W["Resolve Target Ward ID"]
    W --> Q["Query Assignment.objects.current(staff=user)"]
    Q --> M{"target_ward_id IN active_ward_ids?"}
    M -- "No" --> D403
    M -- "Yes" --> OK(["Grant Access & Log VIEW if PatientDetail"])
```

### Pseudocode: `WardAccessRequiredMixin.dispatch(request)`

```text
ALGORITHM CheckWardAccess(request, target_object):
    IF NOT request.user.is_authenticated:
        RETURN RedirectToLogin()

    IF NOT request.user.is_active OR NOT request.user.is_clinical():
        RAISE PermissionDenied("Clinical ward role required")

    today <- LocalDate()
    active_assignments <- QUERY Assignment WHERE
        staff == request.user AND
        staff.is_active == TRUE AND
        start_date <= today AND
        (end_date IS NULL OR end_date >= today)

    allowed_ward_ids <- SET(a.ward_id FOR a IN active_assignments)
    target_ward_id <- ResolveWardID(target_object)

    IF target_ward_id IS NULL OR target_ward_id NOT IN allowed_ward_ids:
        RAISE PermissionDenied("Not currently assigned to this ward")

    RETURN ProceedToView(request)
```

---

## 4. Operational Requests Routing & Handling (Zero Clinical Data)

```mermaid
flowchart TD
    REQ(["Staff Submits MaterialRequest / SupportRequest"]) --> ROUTE["Set routed_to_role (STORE_KEEPER / MATRON / ADMIN / SUPPORT_STAFF)"]
    ROUTE --> INB["Appears in Target Role's Inbox"]
    INB --> ACT{"Handler Role == routed_to_role OR ADMIN?"}
    ACT -- "No" --> DENY["403 PermissionDenied"]
    ACT -- "Yes" --> HTMX["HTMX Action: Acknowledge / Fulfil / Reject"]
    HTMX --> UPD["Update status, acted_by, acted_at, response_note"]
    UPD --> ROW(["Return Updated Table Row Partial"])
```

### Pseudocode: `handle_request_action(request, req_obj, action)`

```text
ALGORITHM HandleOperationalRequest(request, req_obj, action):
    IF request.user.role != req_obj.routed_to_role AND request.user.role != "ADMIN":
        RAISE PermissionDenied("Cannot act on requests routed to another role")

    VALID_MAP <- {"acknowledge": "ACKNOWLEDGED", "fulfil": "FULFILLED", "reject": "REJECTED"}
    IF action NOT IN VALID_MAP:
        RAISE PermissionDenied("Invalid action")

    req_obj.status <- VALID_MAP[action]
    req_obj.acted_by <- request.user
    req_obj.acted_at <- Now()
    IF req_obj.assigned_to IS NULL:
        req_obj.assigned_to <- request.user
    SAVE req_obj

    IF IsHTMXRequest(request):
        RETURN RenderPartialRow(req_obj)
    REDIRECT TO RoleInbox
```

---

## 5. Nurse Escalation & HTMX Notification Polling

### Pseudocode: `raise_escalation` & `poll_notification_badge`

```text
ALGORITHM RaiseEscalation(request, form):
    IF NOT request.user.is_nursing():
        RAISE PermissionDenied("Only nursing staff can raise escalations")

    ward <- form.cleaned_data["ward"]
    IF NOT UserHasWardAccess(request.user, ward.id):
        RAISE PermissionDenied

    IF form.cleaned_data["patient"] IS NOT NULL:
        ASSERT form.cleaned_data["patient"].current_ward_id == ward.id

    escalation <- SaveEscalation(form, raised_by=request.user, status="OPEN")
    REDIRECT TO EscalationInbox

ALGORITHM PollNotificationBadge(request):
    // Polled every 30 seconds via HTMX: hx-trigger="load, every 30s"
    open_mat <- COUNT MaterialRequest WHERE routed_to_role == user.role AND status == "OPEN"
    open_sup <- COUNT SupportRequest WHERE routed_to_role == user.role AND status == "OPEN"
    open_esc <- 0
    IF user.is_clinical():
        ward_ids <- GetCurrentWardIDs(user)
        open_esc <- COUNT Escalation WHERE status == "OPEN" AND
            (ward_id IN ward_ids OR user.role == "MATRON") AND
            (target_role == user.role OR target_user == user)
    RETURN RenderBadge(total = open_mat + open_sup + open_esc)
```

---

## 6. Immutable Audit Log & Field-Level Diff

### Pseudocode: `update_with_audit_diff` & `AuditLog` Immutability

```text
ALGORITHM UpdateWithAuditDiff(user, instance, new_form, audit_fields):
    before <- SnapshotFields(instance, audit_fields)
    BEGIN ATOMIC TRANSACTION:
        updated <- new_form.save()
        after <- SnapshotFields(updated, audit_fields)
        diff <- {}
        FOR field IN audit_fields:
            IF before[field] != after[field]:
                diff[field] <- {"before": before[field], "after": after[field]}
        IF diff IS NOT EMPTY:
            LogAuditEvent(actor=user, action="UPDATE", instance=updated, changes=diff)
    COMMIT TRANSACTION

CLASS AuditLog:
    METHOD save():
        IF self.pk IS NOT NULL:
            RAISE PermissionError("AuditLog is append-only and cannot be modified")
        SUPER.save()

    METHOD delete():
        RAISE PermissionError("AuditLog is immutable and cannot be deleted")
```
