from django.contrib import admin

from .models import Ward, Bed, Patient, Admission

# Optional: only registers AuditEvent if you've added it to models.py
try:
    from .models import AuditEvent
except Exception:
    AuditEvent = None


def _has_model_field(model_cls, field_name: str) -> bool:
    try:
        model_cls._meta.get_field(field_name)
        return True
    except Exception:
        return False


@admin.register(Ward)
class WardAdmin(admin.ModelAdmin):
    search_fields = ("code", "name")

    def get_list_display(self, request):
        cols = ["code", "name"]
        if _has_model_field(Ward, "floor"):
            cols.append("floor")
        return cols


@admin.register(Bed)
class BedAdmin(admin.ModelAdmin):
    search_fields = ("ward__code", "bed_number")

    @admin.display(boolean=True, description="Occupied")
    def is_occupied_display(self, obj):
        # supports either a model field, property, or method
        if hasattr(obj, "is_occupied"):
            val = getattr(obj, "is_occupied")
            return val() if callable(val) else bool(val)
        return False

    def get_list_display(self, request):
        cols = ["ward"]
        if _has_model_field(Bed, "bed_number"):
            cols.append("bed_number")
        if _has_model_field(Bed, "bed_type"):
            cols.append("bed_type")
        if _has_model_field(Bed, "is_active"):
            cols.append("is_active")
        # Always show as computed column (won't crash if missing)
        cols.append("is_occupied_display")
        return cols

    def get_list_filter(self, request):
        filters = ["ward"]
        if _has_model_field(Bed, "bed_type"):
            filters.append("bed_type")
        if _has_model_field(Bed, "is_active"):
            filters.append("is_active")
        return filters


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    def get_list_display(self, request):
        cols = []
        if _has_model_field(Patient, "mrn"):
            cols.append("mrn")
        if _has_model_field(Patient, "full_name"):
            cols.append("full_name")
        if _has_model_field(Patient, "gender"):
            cols.append("gender")
        if _has_model_field(Patient, "phone"):
            cols.append("phone")
        return cols or ["id"]

    def get_search_fields(self, request):
        fields = []
        if _has_model_field(Patient, "mrn"):
            fields.append("mrn")
        if _has_model_field(Patient, "full_name"):
            fields.append("full_name")
        if _has_model_field(Patient, "phone"):
            fields.append("phone")
        return tuple(fields)


@admin.register(Admission)
class AdmissionAdmin(admin.ModelAdmin):
    search_fields = ("patient__mrn", "patient__full_name", "bed__bed_number", "bed__ward__code")

    def get_list_display(self, request):
        cols = ["patient", "bed"]
        if _has_model_field(Admission, "admitted_at"):
            cols.append("admitted_at")
        if _has_model_field(Admission, "discharged_at"):
            cols.append("discharged_at")
        if _has_model_field(Admission, "attending_doctor"):
            cols.append("attending_doctor")
        return cols

    def get_list_filter(self, request):
        filters = []
        # these are safe even if fields exist as relations
        filters.append("bed__ward")
        if _has_model_field(Admission, "discharged_at"):
            filters.append("discharged_at")
        return filters


if AuditEvent is not None:
    @admin.register(AuditEvent)
    class AuditEventAdmin(admin.ModelAdmin):
        list_display = ("created_at", "actor", "action", "method", "path", "status_code")
        list_filter = ("action", "method", "status_code", "created_at")
        search_fields = ("actor__username", "path", "action")
        ordering = ("-created_at",)
