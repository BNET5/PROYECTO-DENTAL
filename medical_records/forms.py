from django import forms

from medical_records.models import MedicalRecord


class MedicalRecordForm(forms.ModelForm):
    class Meta:
        model = MedicalRecord
        fields = (
            "medical_history",
            "dental_history",
            "allergies",
            "medications",
            "reason_for_visit",
            "current_problem",
            "clinical_exam",
            "treatment_plan",
            "notes",
        )
        widgets = {field: forms.Textarea(attrs={"rows": 3}) for field in fields}
