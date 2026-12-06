from django import forms

from accounts.models import User
from appointments.models import Appointment
from patients.models import Patient


class AppointmentForm(forms.ModelForm):
    class Meta:
        model = Appointment
        fields = (
            "patient",
            "dentist",
            "scheduled_at",
            "duration_minutes",
            "reason",
            "status",
        )
        widgets = {
            "scheduled_at": forms.DateTimeInput(
                format="%Y-%m-%dT%H:%M",
                attrs={"type": "datetime-local"},
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["patient"].queryset = Patient.objects.filter(is_active=True)
        self.fields["dentist"].queryset = User.objects.filter(
            role=User.Role.DENTIST, is_active=True
        ).order_by("last_name", "first_name")
        if not self.instance.pk:
            self.fields["status"].disabled = True
            self.fields["status"].initial = Appointment.Status.PENDING
