from django.test import TestCase
from django.urls import reverse
from apps.accounts.models import CustomUser
from apps.pacientes.models import Paciente
from apps.historias.models import HistoriaClinica, Odontograma
from django.utils import timezone

class HistoriaClinicaTest(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(username='dentista', password='password123', role='ODONTOLOGO')
        self.paciente = Paciente.objects.create(
            ci="1234567-LP",
            nombre="Juan",
            apellido="Pérez",
            fecha_nacimiento="1990-05-15",
            sexo="M"
        )
        self.historia = HistoriaClinica.objects.create(
            paciente=self.paciente,
            odontologo=self.user
        )

    def test_historia_creation(self):
        self.assertEqual(str(self.historia), f"HC-{self.paciente.ci} ({self.paciente})")

    def test_odontograma_entry(self):
        odontograma = Odontograma.objects.create(
            historia=self.historia,
            pieza_dental=14,
            estado='CARIES'
        )
        self.assertEqual(odontograma.pieza_dental, 14)
        self.assertEqual(odontograma.estado, 'CARIES')
