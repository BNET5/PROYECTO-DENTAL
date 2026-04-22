from django.test import TestCase
from .models import Paciente
from datetime import date

class PacienteModelTest(TestCase):
    def setUp(self):
        Paciente.objects.create(
            ci="1234567-LP",
            nombre="Juan",
            apellido="Pérez",
            fecha_nacimiento="1990-05-15",
            sexo="M"
        )

    def test_paciente_creation(self):
        juan = Paciente.objects.get(ci="1234567-LP")
        self.assertEqual(str(juan), "Juan Pérez")
        self.assertEqual(juan.sexo, "M")

    def test_edad_calculation(self):
        juan = Paciente.objects.get(ci="1234567-LP")
        today = date.today()
        expected_age = today.year - 1990 - ((today.month, today.day) < (5, 15))
        self.assertEqual(juan.edad, expected_age)
