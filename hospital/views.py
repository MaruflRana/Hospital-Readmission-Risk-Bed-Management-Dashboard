from __future__ import annotations

from functools import wraps
from typing import Callable

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Prefetch, Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .models import Admission, Bed, Patient, Ward


def _in_allowed_groups(user, allowed: tuple[str, ...]) -> bool:
    if not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    return user.groups.filter(name__in=list(allowed)).exists()


def groups_required(*group_names: str) -> Callable:
    """Require login + membership in ANY of the given Django Groups. Superusers always pass."""
    def decorator(view_func: Callable) -> Callable:
        @login_required
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            if _in_allowed_groups(request.user, tuple(group_names)):
                return view_func(request, *args, **kwargs)
            raise PermissionDenied("You do not have access to this page.")
        return _wrapped
    return decorator


def home(request):
    total_beds = Bed.objects.filter(is_active=True).count()
    occupied_beds = (
        Bed.objects.filter(is_active=True, admissions__discharged_at__isnull=True)
        .distinct()
        .count()
    )
    available_beds = max(total_beds - occupied_beds, 0)

    return render(
        request,
        "hospital/home.html",
        {
            "total_beds": total_beds,
            "occupied_beds": occupied_beds,
            "available_beds": available_beds,
        },
    )


@groups_required("Reception", "Nurse", "Manager")
def bed_board(request):
    active_adm_qs = (
        Admission.objects
        .filter(discharged_at__isnull=True)
        .select_related("patient", "attending_doctor", "bed", "bed__ward")
    )

    beds_qs = (
        Bed.objects
        .filter(is_active=True)
        .select_related("ward")
        .order_by("ward__name", "bed_number")
        .prefetch_related(Prefetch("admissions", queryset=active_adm_qs, to_attr="active_admissions"))
    )

    wards = (
        Ward.objects
        .order_by("name")
        .prefetch_related(Prefetch("beds", queryset=beds_qs))
    )

    return render(
        request,
        "hospital/bed_board.html",
        {"wards": wards},
    )


@groups_required("Reception", "Manager")
def admit(request, bed_id: int):
    bed = get_object_or_404(Bed.objects.select_related("ward"), pk=bed_id, is_active=True)

    # Fast block if already occupied
    if Admission.objects.filter(bed=bed, discharged_at__isnull=True).exists():
        messages.error(request, "That bed is already occupied.")
        return redirect("bed_board")

    if request.method == "POST":
        patient_id = (request.POST.get("patient_id") or "").strip()
        if not patient_id:
            messages.error(request, "Select a patient.")
            return redirect("admit", bed_id=bed_id)

        patient = get_object_or_404(Patient, pk=patient_id)
        diagnosis = (request.POST.get("diagnosis") or "").strip()
        notes = (request.POST.get("notes") or "").strip()

        attending_doctor = None
        doctor_id = (request.POST.get("attending_doctor_id") or "").strip()
        if doctor_id:
            User = get_user_model()
            attending_doctor = get_object_or_404(User, pk=doctor_id)

        # Race-safe: lock and re-check
        with transaction.atomic():
            if Admission.objects.select_for_update().filter(bed=bed, discharged_at__isnull=True).exists():
                messages.error(request, "That bed was just occupied by someone else.")
                return redirect("bed_board")

            Admission.objects.create(
                patient=patient,
                bed=bed,
                diagnosis=diagnosis,
                notes=notes,
                attending_doctor=attending_doctor,
            )

        messages.success(request, "Admission created.")
        return redirect("bed_board")

    patients = Patient.objects.order_by("full_name")[:500]
    doctors = get_user_model().objects.filter(is_active=True).order_by("username")[:200]

    return render(
        request,
        "hospital/admit.html",
        {"bed": bed, "patients": patients, "doctors": doctors},
    )


@groups_required("Reception", "Manager")
def discharge_list(request):
    admissions = (
        Admission.objects
        .filter(discharged_at__isnull=True)
        .select_related("patient", "bed", "bed__ward", "attending_doctor")
        .order_by("-admitted_at")
    )
    return render(request, "hospital/discharge_list.html", {"admissions": admissions})


@groups_required("Reception", "Manager")
@require_POST
def discharge_do(request, admission_id: int):
    with transaction.atomic():
        adm = get_object_or_404(Admission.objects.select_for_update(), pk=admission_id)
        if adm.discharged_at is None:
            adm.discharged_at = timezone.now()
            adm.save(update_fields=["discharged_at"])

    messages.success(request, "Patient discharged.")
    return redirect("discharge_list")


@groups_required("Manager")
def management_dashboard(request):
    now = timezone.now()
    cutoff_90 = now - timezone.timedelta(days=90)
    today = timezone.localdate()

    total_beds = Bed.objects.filter(is_active=True).count()
    occupied_beds = (
        Bed.objects.filter(is_active=True, admissions__discharged_at__isnull=True)
        .distinct()
        .count()
    )
    free_beds = max(total_beds - occupied_beds, 0)
    occupancy_rate = (occupied_beds / total_beds) if total_beds else 0.0

    admissions_today = Admission.objects.filter(admitted_at__date=today).count()
    discharges_today = Admission.objects.filter(discharged_at__date=today).count()

    active_admissions = (
        Admission.objects
        .filter(discharged_at__isnull=True)
        .select_related("patient", "bed", "bed__ward")
        .annotate(
            recent90=Count(
                "patient__admissions",
                filter=Q(patient__admissions__admitted_at__gte=cutoff_90),
                distinct=True,
            )
        )
        .order_by("-admitted_at")
    )

    high_risk = active_admissions.filter(recent90__gte=3).count()
    med_risk = active_admissions.filter(recent90=2).count()
    low_risk = active_admissions.filter(recent90__lte=1).count()

    return render(
        request,
        "hospital/management_dashboard.html",
        {
            "total_beds": total_beds,
            "occupied_beds": occupied_beds,
            "free_beds": free_beds,
            "occupancy_rate": occupancy_rate,
            "admissions_today": admissions_today,
            "discharges_today": discharges_today,
            "high_risk": high_risk,
            "med_risk": med_risk,
            "low_risk": low_risk,
            "active_admissions": active_admissions[:25],
        },
    )
