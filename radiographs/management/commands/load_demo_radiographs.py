from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import User
from patients.models import Patient
from radiographs.models import Radiograph
from radiographs.samples import synthetic_radiograph


class Command(BaseCommand):
    help = "Crea imágenes odontológicas sintéticas, marcadas y no clínicas para probar SADiR."

    def add_arguments(self, parser):
        parser.add_argument("--cantidad", type=int, default=50)

    def handle(self, *args, **options):
        quantity = options["cantidad"]
        if not 1 <= quantity <= 50:
            raise CommandError("La cantidad debe estar entre 1 y 50.")

        uploader = User.objects.filter(is_active=True).order_by("-is_superuser", "pk").first()
        if uploader is None:
            raise CommandError("Crea primero un usuario activo con `python manage.py createsuperuser`.")

        patient, _created = Patient.objects.get_or_create(
            document_number="SADIR-DEMO-50-RX",
            defaults={
                "first_name": "Paciente",
                "last_name": "Demostración SADiR",
                "created_by": uploader,
            },
        )

        added = 0
        with transaction.atomic():
            for number in range(1, quantity + 1):
                note = f"CASO SINTÉTICO {number:02d}/50 · NO CLÍNICO · SIN ETIQUETAS DE REFERENCIA"
                if Radiograph.objects.filter(patient=patient, notes=note, is_synthetic=True).exists():
                    continue
                image = synthetic_radiograph(number, 50)
                radiograph_type = (
                    Radiograph.Type.PANORAMIC
                    if number % 3 == 0
                    else Radiograph.Type.PERIAPICAL
                    if number % 3 == 1
                    else Radiograph.Type.BITEWING
                )
                radiograph = Radiograph(
                    patient=patient,
                    uploaded_by=uploader,
                    file_format=Radiograph.FileFormat.PNG,
                    radiograph_type=radiograph_type,
                    notes=note,
                    is_synthetic=True,
                )
                radiograph.image.save(f"demo-{number:02d}.png", ContentFile(image.read()), save=False)
                radiograph.save()
                added += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"{added} imágenes sintéticas añadidas; "
                f"{Radiograph.objects.filter(patient=patient, is_synthetic=True).count()} "
                "casos de demostración disponibles. No son aptas para entrenamiento ni validación clínica."
            )
        )
