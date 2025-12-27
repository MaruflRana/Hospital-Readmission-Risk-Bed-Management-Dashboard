from django import forms
from django.contrib.auth import get_user_model

from .models import Admission, Bed


class AdmissionCreateForm(forms.ModelForm):
    class Meta:
        model = Admission
        fields = ["patient", "bed", "diagnosis", "notes", "attending_doctor"]
        widgets = {
            "diagnosis": forms.TextInput(attrs={"class": "form-control", "placeholder": "e.g., Fever"}),
            "notes": forms.Textarea(attrs={"class": "form-control", "rows": 3, "placeholder": "Optional notes"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Only show FREE, ACTIVE beds (no active admission on them)
        self.fields["bed"].queryset = (
            Bed.objects.filter(is_active=True)
            .exclude(admissions__discharged_at__isnull=True)
            .order_by("ward__code", "bed_number")
        )
        self.fields["bed"].widget.attrs.update({"class": "form-select"})

        self.fields["patient"].widget.attrs.update({"class": "form-select"})

        User = get_user_model()
        self.fields["attending_doctor"].queryset = (
            User.objects.filter(is_active=True).order_by("username")
        )
        self.fields["attending_doctor"].required = False
        self.fields["attending_doctor"].widget.attrs.update({"class": "form-select"})

    def clean_bed(self):
        bed = self.cleaned_data["bed"]
        # Re-check at validation time (extra safety)
        if Admission.objects.filter(bed=bed, discharged_at__isnull=True).exists():
            raise forms.ValidationError("This bed is already occupied. Pick another bed.")
        return bed
