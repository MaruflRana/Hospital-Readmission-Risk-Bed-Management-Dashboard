from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class Ward(models.Model):
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=20, unique=True)
    floor = models.CharField(max_length=20, blank=True)

    def __str__(self):
        return f"{self.code} — {self.name}"


class Bed(models.Model):
    class BedType(models.TextChoices):
        GENERAL = "GENERAL", "General"
        ICU = "ICU", "ICU"
        HDU = "HDU", "HDU"

    ward = models.ForeignKey(Ward, on_delete=models.PROTECT, related_name="beds")
    bed_number = models.CharField(max_length=20)
    bed_type = models.CharField(max_length=20, choices=BedType.choices, default=BedType.GENERAL)
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["ward", "bed_number"], name="uniq_bed_per_ward"),
        ]

    def __str__(self):
        return f"{self.ward.code}-{self.bed_number}"

    @property
    def is_occupied(self) -> bool:
        return self.admissions.filter(discharged_at__isnull=True).exists()


class Patient(models.Model):
    class Gender(models.TextChoices):
        MALE = "M", "Male"
        FEMALE = "F", "Female"
        OTHER = "O", "Other"

    mrn = models.CharField("MRN", max_length=30, unique=True)
    full_name = models.CharField(max_length=120)
    gender = models.CharField(max_length=1, choices=Gender.choices, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)

    phone = models.CharField(max_length=30, blank=True)
    address = models.TextField(blank=True)

    created_at = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return f"{self.mrn} — {self.full_name}"


class Admission(models.Model):
    patient = models.ForeignKey(Patient, on_delete=models.PROTECT, related_name="admissions")
    bed = models.ForeignKey(Bed, on_delete=models.PROTECT, related_name="admissions")

    admitted_at = models.DateTimeField(default=timezone.now)
    discharged_at = models.DateTimeField(null=True, blank=True)

    diagnosis = models.CharField(max_length=255, blank=True)
    notes = models.TextField(blank=True)

    attending_doctor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="attendings",
    )

    class Meta:
        ordering = ["-admitted_at"]

    def __str__(self):
        status = "ACTIVE" if self.discharged_at is None else "DISCHARGED"
        return f"{self.patient.mrn} @ {self.bed} ({status})"

    def clean(self):
        # Prevent invalid discharge times
        if self.discharged_at and self.discharged_at < self.admitted_at:
            raise ValidationError({"discharged_at": "Discharge time cannot be before admit time."})

        # Prevent double-occupying the same bed (application-level rule)
        qs = Admission.objects.filter(bed=self.bed, discharged_at__isnull=True)
        if self.pk:
            qs = qs.exclude(pk=self.pk)
        if qs.exists():
            raise ValidationError({"bed": "This bed already has an active admission."})
        
from django.conf import settings
from django.db import models


class AuditEvent(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_events",
    )

    action = models.CharField(max_length=64)  # e.g., ADMIT, DISCHARGE, LOGOUT, WRITE_ACTION
    path = models.CharField(max_length=255, blank=True)
    method = models.CharField(max_length=10, blank=True)
    status_code = models.IntegerField(null=True, blank=True)

    ip_address = models.CharField(max_length=64, blank=True)
    user_agent = models.TextField(blank=True)

    metadata = models.JSONField(default=dict, blank=True)

    def __str__(self):
        who = getattr(self.actor, "username", None) or "anonymous"
        return f"[{self.created_at:%Y-%m-%d %H:%M:%S}] {who} {self.action} {self.method} {self.path}"

