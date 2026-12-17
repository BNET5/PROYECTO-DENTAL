from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("patients", "0001_initial"),
        ("appointments", "0001_initial"),
    ]

    def assign_existing_dentists(apps, schema_editor):
        Patient = apps.get_model("patients", "Patient")
        Appointment = apps.get_model("appointments", "Appointment")
        database = schema_editor.connection.alias

        for patient in Patient.objects.using(database).filter(created_by__role="dentist"):
            patient.assigned_dentists.add(patient.created_by)
        for appointment in Appointment.objects.using(database).select_related("patient", "dentist"):
            appointment.patient.assigned_dentists.add(appointment.dentist)

    def unassign_existing_dentists(apps, schema_editor):
        Patient = apps.get_model("patients", "Patient")
        database = schema_editor.connection.alias
        for patient in Patient.objects.using(database).all():
            patient.assigned_dentists.clear()

    operations = [
        migrations.AddField(
            model_name="patient",
            name="assigned_dentists",
            field=models.ManyToManyField(
                blank=True,
                limit_choices_to={"is_active": True, "role": "dentist"},
                related_name="assigned_patients",
                to=settings.AUTH_USER_MODEL,
                verbose_name="odontólogos asignados",
            ),
        ),
        migrations.RunPython(assign_existing_dentists, unassign_existing_dentists),
    ]
