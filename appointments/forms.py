from django import forms

from accounts.models import User
from appointments.models import Appointment
from patients.models import Patient
from patients.permissions import visible_patients


class AppointmentForm(forms.ModelForm):
    class Meta:
        model = Appointment
        labels = {"dentist": "Odontólogo"}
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

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["patient"].queryset = (
            visible_patients(user) if user is not None else Patient.objects.filter(is_active=True)
        )
        if user is not None and user.role == User.Role.DENTIST:
            self.fields["dentist"].queryset = User.objects.filter(pk=user.pk)
        else:
            self.fields["dentist"].queryset = User.objects.filter(
                role=User.Role.DENTIST, is_active=True
            ).order_by("last_name", "first_name")
        if not self.instance.pk:
            self.fields["status"].disabled = True
            self.fields["status"].initial = Appointment.Status.PENDING
