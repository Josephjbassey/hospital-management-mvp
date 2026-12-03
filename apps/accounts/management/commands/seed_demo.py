import os
from datetime import date, timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import get_random_string

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.audit.services import log_audit_event, snapshot_fields
from apps.escalations.models import Escalation
from apps.patients.models import Consent, Patient, PatientRecord
from apps.requests.models import Equipment, InventoryItem, MaterialRequest, SupportRequest, Urgency
from apps.wards.models import Assignment, Ward


class Command(BaseCommand):
    help = "Seed demo data: 2 wards, all 7 staff roles, 5 patients with consent, requests, and escalations."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset-passwords",
            action="store_true",
            help="Update existing demo users to the configured DEMO_USER_PASSWORD.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        today = timezone.localdate()
        demo_password = os.environ.get("DEMO_USER_PASSWORD") or f"{get_random_string(10)}!1A"

        # 1. Create 2 wards
        ward_med, _ = Ward.objects.get_or_create(
            code="GMW-01",
            defaults={"name": "General Medical Ward", "ward_type": Ward.WardType.GENERAL, "capacity": 24},
        )
        ward_surg, _ = Ward.objects.get_or_create(
            code="SW-01",
            defaults={"name": "Surgical Ward", "ward_type": Ward.WardType.SURGICAL, "capacity": 18},
        )

        # 2. Create users for every role & department
        role_specs = [
            ("dr_ada", "Ada", "Nwosu", User.Role.DOCTOR, "Internal Medicine", "DOC-001", ward_med),
            ("nurse_joy", "Joy", "Olawale", User.Role.NURSE, "Nursing (Medical)", "NRS-001", ward_med),
            ("charge_ibrahim", "Ibrahim", "Sani", User.Role.CHARGE_NURSE, "Nursing Supervision", "CHN-001", ward_med),
            ("matron_grace", "Grace", "Eze", User.Role.MATRON, "Nursing Administration", "MAT-001", ward_surg),
            ("porter_sam", "Samuel", "Okon", User.Role.SUPPORT_STAFF, "Biomedical & Facility Support", "SUP-001", None),
            ("biomed_samira", "Samira", "Bello", User.Role.BIOMED_TECH, "Biomedical Engineering", "BME-001", None),
            ("store_kemi", "Kemi", "Balogun", User.Role.STORE_KEEPER, "Central Medical Store", "STR-001", None),
            ("admin_tunde", "Tunde", "Adebayo", User.Role.ADMIN, "Hospital IT & Admin", "ADM-001", None),
        ]

        users = {}
        created_credentials = []
        for username, first, last, role, department, staff_id, assigned_ward in role_specs:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    "first_name": first,
                    "last_name": last,
                    "role": role,
                    "department": department,
                    "staff_id": staff_id,
                    "is_active_duty": True,
                    "is_staff": role == User.Role.ADMIN,
                    "is_superuser": role == User.Role.ADMIN,
                },
            )
            if not created and user.department != department:
                user.department = department
                user.save(update_fields=["department"])
            if created or options.get("reset_passwords"):
                user.set_password(demo_password)
                user.save()
                created_credentials.append((username, role, department, demo_password))
            users[role] = user

            if assigned_ward is not None:
                Assignment.objects.get_or_create(
                    staff=user,
                    ward=assigned_ward,
                    defaults={"start_date": today - timedelta(days=7), "shift": Assignment.Shift.MORNING},
                )

        if not ward_med.head_nurse:
            ward_med.head_nurse = users[User.Role.CHARGE_NURSE]
            ward_med.save(update_fields=["head_nurse"])
        if not ward_surg.head_nurse:
            ward_surg.head_nurse = users[User.Role.MATRON]
            ward_surg.save(update_fields=["head_nurse"])

        # 3. Create 5 patients with Consent + initial PatientRecord
        patient_specs = [
            ("Amina", "Bello", date(1992, 5, 14), "F", "Fever and persistent headache", ward_med, "Penicillin"),
            ("Chidi", "Okafor", date(1985, 3, 20), "M", "Hypertensive urgency", ward_med, ""),
            ("Zainab", "Yusuf", date(2001, 11, 2), "F", "Acute malaria", ward_med, "Sulfa drugs"),
            ("Emeka", "Nwachukwu", date(1978, 8, 9), "M", "Post-appendectomy recovery", ward_surg, ""),
            ("Folake", "Adeyemi", date(1995, 1, 27), "F", "Cholecystitis observation", ward_surg, "Latex"),
        ]

        patients = []
        for first, last, dob, sex, complaint, ward, allergies in patient_specs:
            patient, p_created = Patient.objects.get_or_create(
                first_name=first,
                last_name=last,
                date_of_birth=dob,
                defaults={
                    "sex": sex,
                    "phone": "08000000000",
                    "address": "Facility Catchment Area",
                    "next_of_kin_name": f"{last} Family Contact",
                    "next_of_kin_phone": "08099999999",
                    "blood_group": "O+",
                    "genotype": "AA",
                    "allergies": allergies,
                    "presenting_complaint": complaint,
                    "current_ward": ward,
                    "created_by": users[User.Role.NURSE],
                },
            )
            patients.append(patient)
            if p_created:
                Consent.objects.create(
                    patient=patient,
                    purpose=Consent.DEFAULT_PURPOSE,
                    consent_version=Consent.CURRENT_VERSION,
                    given=True,
                    recorded_by=users[User.Role.NURSE],
                )
                rec = PatientRecord.objects.create(
                    patient=patient,
                    record_type=PatientRecord.RecordType.VITALS,
                    title="Admission Baseline Vitals",
                    content="Initial nursing intake vitals.",
                    vitals_bp="120/80",
                    vitals_temp="37.1",
                    vitals_pulse=78,
                    vitals_spo2=98,
                    author=users[User.Role.NURSE],
                )
                log_audit_event(
                    actor=users[User.Role.NURSE],
                    action=AuditLog.Action.CREATE,
                    instance=patient,
                    changes={
                        f: {"before": None, "after": val}
                        for f, val in snapshot_fields(patient, Patient.AUDIT_FIELDS).items()
                    },
                    patient_id=patient.pk,
                    note="Seeded demo patient",
                )
                log_audit_event(
                    actor=users[User.Role.NURSE],
                    action=AuditLog.Action.CREATE,
                    instance=rec,
                    patient_id=patient.pk,
                    note="Seeded baseline vitals",
                )

        # 4. Sample MaterialRequest, SupportRequest, and Escalation
        MaterialRequest.objects.get_or_create(
            requester=users[User.Role.SUPPORT_STAFF],
            ward=ward_med,
            items="Sterile examination gloves (Medium)",
            defaults={
                "quantity": "4 boxes",
                "urgency": Urgency.URGENT,
                "routed_to_role": User.Role.STORE_KEEPER,
            },
        )
        SupportRequest.objects.get_or_create(
            requester=users[User.Role.SUPPORT_STAFF],
            ward=ward_surg,
            category=SupportRequest.Category.CLEANING,
            description="Deep clean Bay 2 after discharge",
            defaults={
                "urgency": Urgency.NORMAL,
                "routed_to_role": User.Role.MATRON,
            },
        )
        Escalation.objects.get_or_create(
            raised_by=users[User.Role.NURSE],
            ward=ward_med,
            patient=patients[0],
            target_type=Escalation.TargetType.SUPERIOR,
            target_role=Escalation.TargetRole.CHARGE_NURSE,
            reason="Patient temperature spiking to 39.2 C; requesting review",
            defaults={"urgency": Urgency.URGENT},
        )

        # 5. Seed Biomedical Equipment Registry & Inventory Thresholds
        eq_monitor, _ = Equipment.objects.get_or_create(
            asset_tag="BME-GMW-001",
            defaults={
                "name": "Multiparameter Patient Monitor",
                "category": Equipment.Category.MONITORING,
                "ward": ward_med,
                "manufacturer": "Mindray",
                "serial_number": "MR-PM-88412",
                "status": Equipment.Status.OPERATIONAL,
                "last_calibrated_at": today - timedelta(days=90),
                "next_calibration_due": today + timedelta(days=90),
            },
        )
        eq_pump, _ = Equipment.objects.get_or_create(
            asset_tag="BME-GMW-002",
            defaults={
                "name": "Syringe Infusion Pump",
                "category": Equipment.Category.INFUSION,
                "ward": ward_med,
                "manufacturer": "B. Braun",
                "serial_number": "BB-IP-22019",
                "status": Equipment.Status.NEEDS_CALIBRATION,
                "last_calibrated_at": today - timedelta(days=200),
                "next_calibration_due": today - timedelta(days=15),
            },
        )
        Equipment.objects.get_or_create(
            asset_tag="BME-SW-001",
            defaults={
                "name": "Benchtop Centrifuge",
                "category": Equipment.Category.LAB,
                "ward": ward_surg,
                "manufacturer": "Eppendorf",
                "serial_number": "EP-CF-55102",
                "status": Equipment.Status.OPERATIONAL,
                "last_calibrated_at": today - timedelta(days=45),
                "next_calibration_due": today + timedelta(days=135),
            },
        )
        Equipment.objects.get_or_create(
            asset_tag="BME-SW-002",
            defaults={
                "name": "Steam Autoclave 60L",
                "category": Equipment.Category.STERILIZATION,
                "ward": ward_surg,
                "manufacturer": "Tuttnauer",
                "serial_number": "TT-AC-90341",
                "status": Equipment.Status.OPERATIONAL,
                "last_calibrated_at": today - timedelta(days=60),
                "next_calibration_due": today + timedelta(days=120),
            },
        )

        InventoryItem.objects.get_or_create(
            sku="SUP-IVC-18G",
            defaults={
                "name": "IV Cannula 18G",
                "category": InventoryItem.Category.CONSUMABLE,
                "quantity_on_hand": 4,
                "reorder_threshold": 10,
                "unit": "boxes",
            },
        )
        InventoryItem.objects.get_or_create(
            sku="LAB-RDT-001",
            defaults={
                "name": "Malaria RDT Reagent Kit",
                "category": InventoryItem.Category.REAGENT,
                "quantity_on_hand": 25,
                "reorder_threshold": 10,
                "unit": "kits",
            },
        )
        InventoryItem.objects.get_or_create(
            sku="BME-SP-001",
            defaults={
                "name": "SpO2 Finger Sensor Cable",
                "category": InventoryItem.Category.SPARE_PART,
                "quantity_on_hand": 2,
                "reorder_threshold": 3,
                "unit": "units",
            },
        )

        SupportRequest.objects.get_or_create(
            requester=users[User.Role.NURSE],
            ward=ward_med,
            equipment=eq_pump,
            category=SupportRequest.Category.CALIBRATION,
            description="Syringe pump flow-rate calibration overdue; verify occlusion alarm.",
            defaults={
                "downtime_status": SupportRequest.DowntimeStatus.DEGRADED,
                "urgency": Urgency.URGENT,
                "routed_to_role": User.Role.BIOMED_TECH,
            },
        )

        self.stdout.write(self.style.SUCCESS("Demo data seeded successfully."))
        if created_credentials:
            self.stdout.write("Demo credentials (local/staging demo):")
            for uname, role, dept, pwd in created_credentials:
                self.stdout.write(f"  - {uname} ({role} · {dept}): {pwd}")
        else:
            self.stdout.write("Demo users already existed; passwords were not modified.")
