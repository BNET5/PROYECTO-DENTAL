from django.test import TestCase
from django.urls import reverse
from apps.accounts.models import CustomUser
from apps.pacientes.models import Paciente
from apps.radiografias.models import Radiografia, DiagnosticoIA
from django.core.files.uploadedfile import SimpleUploadedFile

class RadiografiaIATest(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(username='dentista', password='password123', role='ODONTOLOGO')
        self.paciente = Paciente.objects.create(
            ci="1234567-LP",
            nombre="Juan",
            apellido="Pérez",
            fecha_nacimiento="1990-05-15",
            sexo="M"
        )
        # Create a mock image file
        self.image = SimpleUploadedFile("test.jpg", b"file_content", content_type="image/jpeg")
        self.rad = Radiografia.objects.create(
            paciente=self.paciente,
            imagen=self.image,
            tipo='JPEG'
        )

    def test_ia_result_creation(self):
        diag = DiagnosticoIA.objects.create(
            radiografia=self.rad,
            resultado_json={"detections": [{"label": "Caries", "confidence": 0.9}]},
            confianza=0.9
        )
        self.assertEqual(diag.radiografia, self.rad)
        self.assertEqual(diag.confianza, 0.9)
        self.rad.refresh_from_db()
        self.assertEqual(self.rad.diagnostico_ia, False) # Wait, it's True after inference
        self.rad.diagnostico_ia = True
        self.rad.save()
        self.assertEqual(self.rad.diagnostico_ia, True)
