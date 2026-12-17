from django import forms

from patients.models import Patient


class PatientForm(forms.ModelForm):
    class Meta:
        model = Patient
        fields = ("first_name", "last_name", "document_number", "phone", "email", "birth_date")
        labels = {"document_number": "CI / documento"}
        widgets = {
            "birth_date": forms.DateInput(attrs={"type": "date"}),
        }

    def clean_document_number(self):
        value = self.cleaned_data["document_number"].strip()
        if not value:
            raise forms.ValidationError("El documento de identidad es obligatorio.")
        return value
