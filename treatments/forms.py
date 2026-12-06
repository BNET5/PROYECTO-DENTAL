from django import forms

from patients.models import Patient
from treatments.models import Treatment


class TreatmentForm(forms.ModelForm):
    class Meta:
        model = Treatment
        fields = ("name", "tooth_number", "treatment_date", "status", "cost", "notes")
        widgets = {
            "treatment_date": forms.DateInput(attrs={"type": "date"}),
            "notes": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, patient, **kwargs):
        super().__init__(*args, **kwargs)
        self.patient = patient

    def save(self, commit=True):
        treatment = super().save(commit=False)
        treatment.patient = self.patient
        if commit:
            treatment.save()
        return treatment
