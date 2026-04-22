from django.test import TestCase, Client
from django.urls import reverse
from .models import CustomUser, AuditoriaAcceso
from apps.pacientes.models import Paciente

class AuditoriaTest(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(username='admin', password='password123', role='ADMIN')
        self.paciente = Paciente.objects.create(
            ci="1234567-LP",
            nombre="Juan",
            apellido="Pérez",
            fecha_nacimiento="1990-05-15",
            sexo="M"
        )
        self.client = Client()
        self.client.login(username='admin', password='password123')

    def test_audit_log_on_access(self):
        # Access a sensitive page
        url = reverse('paciente_detail', kwargs={'pk': self.paciente.pk})
        self.client.get(url)
        
        # Check if audit entry was created
        audit_count = AuditoriaAcceso.objects.count()
        self.assertEqual(audit_count, 1)
        audit = AuditoriaAcceso.objects.first()
        self.assertEqual(audit.usuario, self.user)
        self.assertEqual(audit.modelo_afectado, 'paciente')
