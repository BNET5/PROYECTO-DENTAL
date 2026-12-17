import os
from datetime import date, datetime, time, timedelta

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django
django.setup()

from django.utils import timezone
from django.contrib.auth.models import Permission
from django.db.models import Q
from accounts.models import User
from patients.models import Patient
from medical_records.models import MedicalRecord
from appointments.models import Appointment
from treatments.models import Treatment
from odontograms.models import OdontogramFinding

password = os.environ.get("DEMO_DENTIST_PASSWORD")
if not password:
    raise SystemExit("Define DEMO_DENTIST_PASSWORD en el entorno antes de crear datos demo.")

user, _ = User.objects.get_or_create(
    username="juan.inofuentes",
    defaults={"first_name": "Juan", "last_name": "Inofuentes", "email": "juan.inofuentes@example.invalid", "role": "dentist"},
)
user.first_name, user.last_name, user.email, user.role = "Juan", "Inofuentes", "juan.inofuentes@example.invalid", "dentist"
user.is_active = True
user.set_password(password)
user.save()

admin_password = os.environ.get("DEMO_VICTOR_PASSWORD")
if admin_password:
    demo_admin, _ = User.objects.get_or_create(
        username="victor.hugo",
        defaults={
            "first_name": "Victor Hugo",
            "last_name": "Cruz Amaru",
            "email": "victor.hugo@example.invalid",
            "role": "administrator",
        },
    )
    demo_admin.first_name = "Victor Hugo"
    demo_admin.last_name = "Cruz Amaru"
    demo_admin.email = "victor.hugo@example.invalid"
    demo_admin.role = "administrator"
    demo_admin.is_active = True
    demo_admin.is_staff = True
    demo_admin.set_password(admin_password)
    demo_admin.save()
    demo_admin.user_permissions.set(
        Permission.objects.filter(
            Q(codename__startswith="view_")
            | Q(codename__startswith="add_")
            | Q(codename__startswith="change_")
        )
    )

creator = User.objects.filter(is_superuser=True).first() or user
names = ["Ana", "Luis", "Maria", "Carlos", "Sofia", "Diego", "Valeria", "Mateo", "Camila", "Jose"]
surnames = ["Quispe", "Mamani", "Flores", "Condori", "Rojas", "Choque", "Vargas", "Perez", "Lopez", "Cruz"]
base = timezone.localdate() + timedelta(days=1)

for i in range(50):
    n = i + 1
    document_number = f"PAC-DEMO-CI-{n:04d}"
    patient = Patient.objects.filter(document_number=document_number).first()
    if patient is None:
        patient = Patient.objects.filter(document_number=f"PAC-{n:04d}").first()
        if patient is not None:
            patient.document_number = document_number
            patient.save(update_fields=("document_number", "updated_at"))
    if patient is None:
        patient, _ = Patient.objects.get_or_create(
            document_number=document_number,
            defaults={
                "first_name": names[i % len(names)],
                "last_name": f"{surnames[(i * 3) % len(surnames)]} {surnames[(i * 7 + 2) % len(surnames)]}",
                "phone": f"DEMO-{n:04d}",
                "email": f"paciente{n:02d}@example.invalid",
                "birth_date": date(1980 + i % 30, 1 + i % 12, 1 + i % 27),
                "created_by": creator,
            },
        )
    patient.phone = f"DEMO-{n:04d}"
    patient.save(update_fields=("phone",))
    patient.assigned_dentists.add(user)

    MedicalRecord.objects.get_or_create(
        patient=patient,
        defaults={
            "medical_history": "SIMULACION: antecedente ficticio para demostracion.",
            "dental_history": "SIMULACION: visita odontologica de ejemplo.",
            "allergies": "Sin dato clinico; registro ficticio.",
            "medications": "No aplica en esta demostracion.",
            "reason_for_visit": "Control odontologico demostrativo.",
            "current_problem": "Caso sintetico para mostrar el flujo del sistema.",
            "clinical_exam": "Dato simulado; requiere evaluacion profesional.",
            "treatment_plan": "Plan de ejemplo sujeto a valoracion odontologica.",
            "notes": "PACIENTE SINTETICO; no representa una persona real ni un diagnostico.",
            "created_by": creator,
            "updated_by": creator,
        },
    )
    tooth = ["11", "16", "21", "26", "31", "36", "41", "46"][i % 8]
    OdontogramFinding.objects.get_or_create(
        patient=patient,
        tooth_number=tooth,
        surface="occlusal",
        finding="Registro demostrativo",
        defaults={"notes": "Hallazgo sintetico; no constituye diagnostico.", "recorded_by": creator},
    )
    Treatment.objects.get_or_create(
        patient=patient,
        name="Procedimiento de demostracion",
        tooth_number=tooth,
        defaults={
            "treatment_date": timezone.localdate(),
            "status": ["planned", "in_progress", "completed"][i % 3],
            "cost": "0.00",
            "notes": "Dato de prueba sin valor clinico.",
            "professional": user,
        },
    )
    day = base + timedelta(days=i // 8)
    scheduled = timezone.make_aware(datetime.combine(day, time(9 + i % 8, 0)))
    Appointment.objects.get_or_create(
        patient=patient,
        reason="Control odontologico demostrativo",
        defaults={
            "scheduled_at": scheduled,
            "dentist": user,
            "duration_minutes": 30,
            "reason": "Control odontologico demostrativo",
            "status": ["pending", "confirmed", "completed", "rescheduled"][i % 4],
            "created_by": creator,
        },
    )

print({
    "demo_patients": Patient.objects.filter(document_number__startswith="PAC-DEMO-CI-").count(),
    "demo_records": MedicalRecord.objects.filter(patient__document_number__startswith="PAC-DEMO-CI-").count(),
    "demo_appointments": Appointment.objects.filter(patient__document_number__startswith="PAC-DEMO-CI-").count(),
    "demo_treatments": Treatment.objects.filter(patient__document_number__startswith="PAC-DEMO-CI-").count(),
    "demo_findings": OdontogramFinding.objects.filter(patient__document_number__startswith="PAC-DEMO-CI-").count(),
})

