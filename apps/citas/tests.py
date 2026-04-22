from django.test import TestCase
from django.utils import timezone
from apps.accounts.models import CustomUser
from apps.pacientes.models import Paciente
from apps.citas.models import Cita

class CitaModelTest(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(username='dentista', password='password123', role='ODONTOLOGO')
        self.paciente = Paciente.objects.create(
            ci="1234567-LP",
            nombre="Juan",
            apellido="Pérez",
            fecha_nacimiento="1990-05-15",
            sexo="M"
        )

    def test_cita_creation(self):
        fecha = timezone.now() + timezone.timedelta(days=1)
        cita = Cita.objects.create(
            paciente=self.paciente,
            odontologo=self.user,
            fecha_hora=fecha,
            tipo="Limpieza"
        )
        self.assertEqual(cita.estado, 'PRO')
        self.assertEqual(cita.recordatorio_enviado, False)
