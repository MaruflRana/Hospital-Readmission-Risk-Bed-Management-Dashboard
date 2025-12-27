from __future__ import annotations

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from hospital.models import Ward, Bed, Patient, Admission

DEMO_PREFIX = "DEMO"


def has_field(model_cls, field_name: str) -> bool:
    try:
        model_cls._meta.get_field(field_name)
        return True
    except Exception:
        return False


def set_if_exists(obj, field_name: str, value):
    if has_field(obj.__class__, field_name):
        setattr(obj, field_name, value)


class Command(BaseCommand):
    help = "Seed demo data (wards, beds, patients, admissions) for the hospital dashboard."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Delete DEMO* rows first, then reseed.")
        parser.add_argument("--wards", type=int, default=2)
        parser.add_argument("--beds-per-ward", type=int, default=6)
        parser.add_argument("--patients", type=int, default=12)

    @transaction.atomic
    def handle(self, *args, **opts):
        reset = bool(opts["reset"])
        n_wards = max(int(opts["wards"]), 1)
        beds_per_ward = max(int(opts["beds_per_ward"]), 1)
        n_patients = max(int(opts["patients"]), 1)

        now = timezone.now()

        if reset:
            Admission.objects.filter(bed__ward__code__startswith=f"{DEMO_PREFIX}-").delete()
            Admission.objects.filter(patient__mrn__startswith=f"{DEMO_PREFIX}").delete()
            Bed.objects.filter(ward__code__startswith=f"{DEMO_PREFIX}-").delete()
            Ward.objects.filter(code__startswith=f"{DEMO_PREFIX}-").delete()
            Patient.objects.filter(mrn__startswith=f"{DEMO_PREFIX}").delete()

        User = get_user_model()
        doctor = User.objects.filter(is_active=True, is_staff=True).order_by("id").first()

        # 1) Wards + Beds
        for i in range(n_wards):
            code = f"{DEMO_PREFIX}-{chr(ord('A') + i)}"
            name = f"Demo Ward {chr(ord('A') + i)}"

            ward, _ = Ward.objects.get_or_create(code=code, defaults={"name": name})
            if has_field(Ward, "name") and getattr(ward, "name", None) != name:
                ward.name = name
                ward.save(update_fields=["name"])

            for b in range(1, beds_per_ward + 1):
                bed, _ = Bed.objects.get_or_create(ward=ward, bed_number=b)
                set_if_exists(bed, "is_active", True)
                if has_field(Bed, "bed_type") and not getattr(bed, "bed_type", ""):
                    bed.bed_type = "GENERAL"
                bed.save()

        # 2) Patients
        demo_patients = []
        for i in range(1, n_patients + 1):
            mrn = f"{DEMO_PREFIX}{i:04d}"
            full_name = f"Demo Patient {i:02d}"
            p, _ = Patient.objects.get_or_create(mrn=mrn, defaults={"full_name": full_name})
            if has_field(Patient, "full_name") and getattr(p, "full_name", "") != full_name:
                p.full_name = full_name
                p.save(update_fields=["full_name"])
            demo_patients.append(p)

        demo_beds = list(
            Bed.objects.filter(ward__code__startswith=f"{DEMO_PREFIX}-")
            .order_by("ward__code", "bed_number")
        )

        if not demo_beds or not demo_patients:
            self.stdout.write(self.style.WARNING("No demo beds/patients found. Seed aborted."))
            return

        def create_discharged(patient, bed, days_ago_admit: int, days_ago_discharge: int):
            Admission.objects.create(
                patient=patient,
                bed=bed,
                admitted_at=now - timedelta(days=days_ago_admit),
                discharged_at=now - timedelta(days=days_ago_discharge),
                diagnosis="Follow-up",
                notes="Demo discharged admission",
                attending_doctor=doctor,
            )

        def create_active(patient, bed, days_ago_admit: int):
            Admission.objects.create(
                patient=patient,
                bed=bed,
                admitted_at=now - timedelta(days=days_ago_admit),
                discharged_at=None,
                diagnosis="Observation",
                notes="Demo active admission",
                attending_doctor=doctor,
            )

        # 3) Risk history in last 90 days
        p1 = demo_patients[0]
        b1 = demo_beds[0]
        create_discharged(p1, b1, 60, 58)
        create_discharged(p1, b1, 30, 28)

        if len(demo_patients) >= 2 and len(demo_beds) >= 2:
            p2 = demo_patients[1]
            b2 = demo_beds[1]
            create_discharged(p2, b2, 40, 39)

        # 4) Active admissions (occupy a few beds)
        active_targets = min(6, len(demo_beds), len(demo_patients))
        for idx in range(active_targets):
            bed = demo_beds[idx]
            if Admission.objects.filter(bed=bed, discharged_at__isnull=True).exists():
                continue
            patient = demo_patients[idx]
            if idx == 0:
                patient = demo_patients[0]
            if idx == 1 and len(demo_patients) >= 2:
                patient = demo_patients[1]
            create_active(patient, bed, 1 + idx)

        self.stdout.write(self.style.SUCCESS("✅ Seed complete"))
