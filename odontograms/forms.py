from django import forms

from odontograms.models import OdontogramFinding


class OdontogramFindingForm(forms.ModelForm):
    class Meta:
        model = OdontogramFinding
        fields = ("tooth_number", "surface", "finding", "notes")
        widgets = {"notes": forms.Textarea(attrs={"rows": 3})}
