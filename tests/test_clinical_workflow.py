import base64
import hashlib
import hmac
import io
import json
import os
import sqlite3
import tempfile
import zipfile
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

from django.core import mail
from django.core.management.base import CommandError
from django.db import connection
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image
from pydicom.dataset import FileDataset, FileMetaDataset
from pydicom.uid import ExplicitVRLittleEndian, SecondaryCaptureImageStorage, generate_uid
import numpy as np
from django.core.management import call_command
from django.core.exceptions import ValidationError
from django.core.cache import cache
from accounts.validators import SADiRPasswordValidator

from accounts.models import User
from appointments.models import Appointment
from audit.models import AuditEvent
from ai_integration.anthropic import AnthropicReportProvider
from ai_integration.providers import MedecroProvider, ProviderNotConfigured
from ai_integration.roboflow import RoboflowInferenceError, RoboflowProvider, _validated_predictions
from medical_records.models import MedicalRecord, MedicalRecordVersion
from odontograms.models import OdontogramFinding
from patients.models import Patient
from radiographs.models import AITransferConsent, Radiograph, RadiographReview
from treatments.models import Treatment
from whatsapp.client import WhatsAppAPIError, send_template_message
from whatsapp.configuration import WhatsAppConfiguration
from whatsapp.models import WhatsAppConsent, WhatsAppMessage
from whatsapp.services import send_appointment_reminder


class ClinicalWorkflowTests(TransactionTestCase):
    def setUp(self):
        self.dentist = User.objects.create_user(
            username="dentist", password="Test-password-93!", role=User.Role.DENTIST
        )
        self.receptionist = User.objects.create_user(
            username="frontdesk", password="Test-password-93!", role=User.Role.RECEPTIONIST
        )
        self.patient = Patient.objects.create(
            first_name="Paciente",
            last_name="Sintético",
            document_number="TEST-001",
            created_by=self.receptionist,
        )
        self.patient.assigned_dentists.add(self.dentist)

    def test_login_shows_password_recovery_link(self):
        response = self.client.get(reverse("login"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "¿Olvidaste tu contraseña?")
        self.assertContains(response, f'href="{reverse("password_reset")}"')

    def test_security_headers_are_applied(self):
        response = self.client.get(reverse("login"))
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")
        self.assertIn("frame-ancestors 'none'", response["Content-Security-Policy"])
        self.assertEqual(response["Permissions-Policy"], "camera=(), microphone=(), geolocation=(self)")

    def test_password_validator_requires_iso_security_mix(self):
        validator = SADiRPasswordValidator()
        with self.assertRaises(ValidationError):
            validator.validate("alllowercase123")
        validator.validate("SadirSeguro123!")

    def test_failed_logins_are_audited_and_lock_out(self):
        cache.clear()
        for attempt in range(5):
            response = self.client.post(
                reverse("login"),
                {"username": "dentist", "password": "incorrect"},
                HTTP_X_FORWARDED_FOR=f"198.51.100.{attempt + 1}",
                follow=True,
            )
        self.assertContains(response, "15 minutos")
        self.assertTrue(
            AuditEvent.objects.filter(
                action="account.login",
                outcome="failure",
                resource_id="dentist",
            ).exists()
        )

    def test_new_superuser_receives_administrator_role(self):
        administrator = User.objects.create_superuser(
            username="system-admin", password="Test-password-93!"
        )
        self.assertEqual(administrator.role, User.Role.ADMINISTRATOR)

    def test_dentist_cannot_open_unassigned_patient_by_url(self):
        other_dentist = User.objects.create_user(
            username="other-dentist", password="Test-password-93!", role=User.Role.DENTIST
        )
        unassigned_patient = Patient.objects.create(
            first_name="Sin",
            last_name="Asignación",
            document_number="TEST-UNASSIGNED",
            created_by=self.receptionist,
        )
        self.client.force_login(other_dentist)

        for route in ("patient_detail", "record_detail", "odontogram_detail", "treatment_list", "radiograph_list"):
            with self.subTest(route=route):
                response = self.client.get(reverse(route, args=(unassigned_patient.pk,)))
                self.assertEqual(response.status_code, 404)

    def test_dentist_created_patient_is_assigned_to_creator(self):
        self.client.force_login(self.dentist)
        response = self.client.post(
            reverse("patient_create"),
            {
                "first_name": "Nuevo",
                "last_name": "Paciente",
                "document_number": "TEST-002",
                "phone": "",
                "email": "",
                "birth_date": "",
            },
        )
        self.assertEqual(response.status_code, 302)
        created_patient = Patient.objects.get(document_number="TEST-002")
        self.assertTrue(created_patient.assigned_dentists.filter(pk=self.dentist.pk).exists())

    def test_sqlite_backup_is_encrypted_and_restore_refuses_a_nonempty_database(self):
        encryption_key = base64.urlsafe_b64encode(b"sadir-test-key-32-bytes-long!!!!").decode()
        with tempfile.TemporaryDirectory() as temporary_dir:
            output_path = Path(temporary_dir) / "sadir.sadir"
            media_root = Path(temporary_dir) / "private_media"
            media_root.mkdir()
            with override_settings(PRIVATE_MEDIA_ROOT=media_root):
                with patch.dict(os.environ, {"BACKUP_ENCRYPTION_KEY": encryption_key}):
                    call_command("backup_sadir", output=str(output_path), verbosity=0)
                self.assertTrue(output_path.is_file())
                self.assertTrue(output_path.read_bytes().startswith(b"SADIRBK1"))
                with self.assertRaises(CommandError):
                    from config.management.commands.restore_sadir import Command as RestoreCommand

                    RestoreCommand._restore_sqlite(Path(temporary_dir) / "snapshot.sqlite3")

    def test_sqlite_snapshot_restores_to_an_empty_database(self):
        from config.management.commands.restore_sadir import Command as RestoreCommand

        with tempfile.TemporaryDirectory() as temporary_dir:
            snapshot_path = Path(temporary_dir) / "snapshot.sqlite3"
            target_path = Path(temporary_dir) / "empty.sqlite3"
            source = sqlite3.connect(snapshot_path)
            connection.ensure_connection()
            connection.connection.backup(source)
            source.close()
            sqlite3.connect(target_path).close()

            from django.db.backends.sqlite3.base import DatabaseWrapper

            restore_settings = connection.settings_dict.copy()
            restore_settings["NAME"] = str(target_path)
            restore_connection = DatabaseWrapper(restore_settings, alias="restore_test")
            RestoreCommand._restore_sqlite(snapshot_path, restore_connection)
            restored_database = sqlite3.connect(target_path)
            try:
                self.assertEqual(
                    restored_database.execute("SELECT COUNT(*) FROM patients_patient").fetchone()[0],
                    1,
                )
            finally:
                restored_database.close()

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_password_reset_email_can_set_a_new_password(self):
        self.receptionist.email = "frontdesk@example.test"
        self.receptionist.save(update_fields=["email"])

        response = self.client.post(
            reverse("password_reset"), {"email": self.receptionist.email}
        )
        self.assertRedirects(response, reverse("password_reset_done"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("Restablece tu contraseña", mail.outbox[0].subject)
        reset_path = mail.outbox[0].body.split("http://testserver", 1)[1].split()[0]

        response = self.client.get(f"http://testserver{reset_path}", follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Crear contraseña nueva")
        response = self.client.post(
            response.request["PATH_INFO"],
            {
                "new_password1": "N3w-Cl1nic!Secure-Password-2026",
                "new_password2": "N3w-Cl1nic!Secure-Password-2026",
            },
        )
        self.assertRedirects(response, reverse("password_reset_complete"))
        self.receptionist.refresh_from_db()
        self.assertTrue(
            self.receptionist.check_password("N3w-Cl1nic!Secure-Password-2026")
        )

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_password_reset_response_does_not_disclose_unknown_email(self):
        response = self.client.post(
            reverse("password_reset"), {"email": "unknown@example.test"}
        )
        self.assertRedirects(response, reverse("password_reset_done"))
        self.assertEqual(mail.outbox, [])

    def test_receptionist_can_register_patients(self):
        self.client.force_login(self.receptionist)
        response = self.client.post(
            reverse("patient_create"),
            {
                "first_name": "Ana",
                "last_name": "Ejemplo",
                "document_number": "TEST-002",
                "phone": "",
                "email": "",
                "birth_date": "",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Patient.objects.filter(document_number="TEST-002").exists())
        self.assertTrue(AuditEvent.objects.filter(action="patient.created").exists())

    def test_receptionist_cannot_access_medical_record(self):
        self.client.force_login(self.receptionist)
        response = self.client.get(reverse("record_detail", args=(self.patient.pk,)))
        self.assertEqual(response.status_code, 403)

    def test_dentist_can_create_and_version_medical_record(self):
        self.client.force_login(self.dentist)
        url = reverse("record_edit", args=(self.patient.pk,))
        first = self.client.post(url, {"medical_history": "Antecedente A"})
        self.assertEqual(first.status_code, 302)
        record = MedicalRecord.objects.get(patient=self.patient)
        second = self.client.post(url, {"medical_history": "Antecedente B"})
        self.assertEqual(second.status_code, 302)
        record.refresh_from_db()
        self.assertEqual(record.medical_history, "Antecedente B")
        self.assertEqual(MedicalRecordVersion.objects.filter(record=record).count(), 1)
        self.assertEqual(record.versions.get().snapshot["medical_history"], "Antecedente A")

    def test_receptionist_can_schedule_appointment_but_time_conflicts_are_rejected(self):
        self.client.force_login(self.receptionist)
        starts_at = timezone.now() + timedelta(days=2)
        payload = {
            "patient": self.patient.pk,
            "dentist": self.dentist.pk,
            "scheduled_at": starts_at.strftime("%Y-%m-%dT%H:%M"),
            "duration_minutes": 30,
            "reason": "Control",
        }
        response = self.client.post(reverse("appointment_create"), payload)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Appointment.objects.count(), 1)
        response = self.client.post(reverse("appointment_create"), payload)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Appointment.objects.count(), 1)

    def test_application_header_has_back_button_without_environment_breadcrumb(self):
        self.client.force_login(self.receptionist)
        response = self.client.get(reverse("appointment_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'data-back-link')
        self.assertContains(response, "Volver")
        self.assertNotContains(response, "Entorno local")

    def test_admin_home_is_organized_in_plain_spanish(self):
        administrator = User.objects.create_superuser(
            username="siteadmin",
            email="siteadmin@example.test",
            password="test-password-123",
        )
        self.client.force_login(administrator)
        response = self.client.get(reverse("admin:index"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "admin-index")
        self.assertContains(response, "Administración")
        self.assertContains(response, "<h1>Administración</h1>", html=True)
        self.assertNotContains(response, '<div class="breadcrumbs">')
        self.assertNotContains(response, "<h1>Panel de administración</h1>", html=True)
        self.assertContains(response, "Usuarios y acceso")
        self.assertContains(response, "Historias clínicas")
        self.assertContains(response, 'href="/" data-back-link')
        self.assertContains(response, '<a class="admin-system-home" href="/">')
        self.assertContains(response, "Inicio SADiR")
        self.assertContains(response, ">Volver</span>", html=False)
        self.assertNotContains(response, "Ver el sitio")
        self.assertContains(response, "Cambiar contraseña")
        self.assertContains(response, "Cerrar sesión")
        self.assertContains(response, 'class="admin-user-actions"')
        self.assertContains(response, "theme-toggle")
        self.assertContains(response, "¿Qué puedes hacer aquí?")

        user_list = self.client.get(reverse("admin:accounts_user_changelist"))
        self.assertEqual(user_list.status_code, 200)
        self.assertContains(user_list, 'href="/admin/" data-back-link')
        self.assertNotContains(user_list, "Ver el sitio")
        self.assertNotContains(user_list, 'aria-label="Guía-rastro"')

        appointment_list = self.client.get(
            reverse("admin:appointments_appointment_changelist")
        )
        self.assertEqual(appointment_list.status_code, 200)
        self.assertNotContains(appointment_list, "Inicio ›")
        self.assertNotContains(appointment_list, 'aria-label="Guía-rastro"')
        self.assertContains(appointment_list, 'id="changelist-filter"')
        self.assertContains(appointment_list, 'id="changelist-search"')
        self.assertContains(appointment_list, 'id="searchbar"')
        self.assertContains(appointment_list, "Pendiente")

    def test_appointment_calendar_shows_selected_day_and_excludes_cancelled(self):
        self.client.force_login(self.receptionist)
        starts_at = (timezone.now() + timedelta(days=2)).replace(second=0, microsecond=0)
        appointment = Appointment.objects.create(
            patient=self.patient,
            dentist=self.dentist,
            scheduled_at=starts_at,
            duration_minutes=30,
            reason="Control dental",
            created_by=self.receptionist,
        )
        cancelled = Appointment.objects.create(
            patient=self.patient,
            dentist=self.dentist,
            scheduled_at=starts_at + timedelta(hours=1),
            duration_minutes=30,
            reason="Cita cancelada",
            status=Appointment.Status.CANCELLED,
            created_by=self.receptionist,
        )
        selected_date = timezone.localtime(appointment.scheduled_at).date()
        month_param = selected_date.strftime("%Y-%m")
        response = self.client.get(
            reverse("appointment_list"),
            {"month": month_param, "date": selected_date.isoformat()},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["selected_date"], selected_date)
        self.assertEqual(response.context["month_appointment_count"], 1)
        self.assertEqual(response.context["day_appointment_count"], 1)
        self.assertContains(response, "Control dental")
        self.assertContains(response, "Pendiente")
        self.assertNotContains(response, "Cita cancelada")
        self.assertContains(response, 'aria-label="Pacientes y expedientes"')
        self.assertNotContains(response, "Historias clínicas")
        self.assertNotContains(response, "Odontogramas")
        self.assertNotContains(response, "Radiografías")
        self.assertTrue(Appointment.objects.filter(pk=cancelled.pk).exists())

    def test_appointment_calendar_invalid_query_dates_fall_back_to_current_month(self):
        self.client.force_login(self.receptionist)
        response = self.client.get(
            reverse("appointment_list"),
            {"month": "not-a-month", "date": "invalid"},
        )
        self.assertEqual(response.status_code, 200)
        today = timezone.localdate()
        self.assertEqual(
            response.context["month_param"],
            today.strftime("%Y-%m"),
        )
        self.assertEqual(response.context["selected_date"], today)

    def test_calendar_today_summary_is_independent_of_the_browsed_month(self):
        self.client.force_login(self.receptionist)
        today = timezone.localtime(timezone.now()).replace(
            hour=9,
            minute=0,
            second=0,
            microsecond=0,
        )
        Appointment.objects.create(
            patient=self.patient,
            dentist=self.dentist,
            scheduled_at=today,
            duration_minutes=30,
            reason="Consulta de hoy",
            created_by=self.receptionist,
        )
        response = self.client.get(
            reverse("appointment_list"),
            {"month": "2020-01"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["today_appointment_count"], 1)
        self.assertEqual(response.context["month_appointment_count"], 0)

    def test_calendar_new_appointment_prefills_selected_date(self):
        self.client.force_login(self.receptionist)
        selected_date = (timezone.localdate() + timedelta(days=3)).isoformat()
        response = self.client.get(
            reverse("appointment_create"),
            {"date": selected_date},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["form"]["scheduled_at"].value(),
            f"{selected_date}T09:00",
        )

    def test_dentist_can_record_fdi_finding(self):
        self.client.force_login(self.dentist)
        response = self.client.post(
            reverse("finding_create", args=(self.patient.pk,)),
            {
                "tooth_number": "11",
                "surface": "vestibular",
                "finding": "Restauración",
                "notes": "",
            },
        )
        self.assertEqual(response.status_code, 302)
        finding = OdontogramFinding.objects.get(patient=self.patient)
        self.assertEqual(finding.tooth_number, "11")

    def test_dentist_can_register_treatment_for_patient(self):
        self.client.force_login(self.dentist)
        response = self.client.post(
            reverse("treatment_create", args=(self.patient.pk,)),
            {
                "name": "Control odontológico",
                "tooth_number": "11",
                "treatment_date": timezone.localdate().isoformat(),
                "status": Treatment.Status.PLANNED,
                "cost": "100.00",
                "notes": "",
            },
        )
        self.assertEqual(response.status_code, 302)
        treatment = Treatment.objects.get(patient=self.patient)
        self.assertEqual(treatment.professional, self.dentist)

    def test_unconfigured_ai_provider_fails_explicitly_without_fake_result(self):
        with self.assertRaises(ProviderNotConfigured):
            MedecroProvider().validate_connection()

    def test_receptionist_cannot_access_treatments(self):
        self.client.force_login(self.receptionist)
        response = self.client.get(reverse("treatment_list", args=(self.patient.pk,)))
        self.assertEqual(response.status_code, 403)

    def test_odontogram_renders_permanent_and_primary_teeth(self):
        self.client.force_login(self.dentist)
        response = self.client.get(reverse("odontogram_detail", args=(self.patient.pk,)))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'data-tooth="11"')
        self.assertContains(response, 'data-tooth="55"')
        self.assertContains(response, "Dentición permanente")
        self.assertContains(response, "Dentición temporal")

    def test_selected_odontogram_tooth_is_prefilled_for_finding(self):
        self.client.force_login(self.dentist)
        response = self.client.get(
            reverse("finding_create", args=(self.patient.pk,)),
            {"tooth": "11"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["form"]["tooth_number"].value(), "11")

    def test_odontogram_assistant_returns_local_non_diagnostic_guidance(self):
        self.client.force_login(self.dentist)
        response = self.client.post(
            reverse("odontogram_assistant", args=(self.patient.pk,)),
            {"tooth_number": "11", "topic": "dolor"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["pieza"], "11")
        self.assertIn("no es diagnóstico", response.json()["aviso"])
        self.assertGreaterEqual(len(response.json()["preguntas"]), 3)

    def test_odontogram_assistant_rejects_invalid_tooth_or_topic(self):
        self.client.force_login(self.dentist)
        response = self.client.post(
            reverse("odontogram_assistant", args=(self.patient.pk,)),
            {"tooth_number": "99", "topic": "diagnostico"},
        )
        self.assertEqual(response.status_code, 400)

    def test_demo_radiograph_command_is_idempotent_and_marks_images_synthetic(self):
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                call_command("load_demo_radiographs", cantidad=3, stdout=io.StringIO())
                call_command("load_demo_radiographs", cantidad=3, stdout=io.StringIO())
                demo_patient = Patient.objects.get(document_number="SADIR-DEMO-50-RX")
                samples = Radiograph.objects.filter(patient=demo_patient)
                self.assertEqual(samples.count(), 3)
                self.assertTrue(all(sample.is_synthetic for sample in samples))
                self.assertTrue(all("NO CLÍNICO" in sample.notes for sample in samples))

    def test_clinic_location_shows_city_and_external_map_link(self):
        self.client.force_login(self.receptionist)
        response = self.client.get(reverse("clinic_location"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "24 Av. 16 de Julio")
        self.assertContains(response, "google.com/maps/search")
        self.assertContains(response, "-16.4944599")

    def test_whatsapp_page_reports_unconfigured_api_without_simulation(self):
        self.client.force_login(self.receptionist)
        response = self.client.get(reverse("whatsapp_dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Configuración pendiente")
        self.assertContains(response, "plantilla aprobada")

    def test_whatsapp_api_rejects_missing_credentials(self):
        with override_settings(
            WHATSAPP_API_VERSION="",
            WHATSAPP_PHONE_NUMBER_ID="",
            WHATSAPP_ACCESS_TOKEN="",
            WHATSAPP_APP_SECRET="",
            WHATSAPP_WEBHOOK_VERIFY_TOKEN="",
            WHATSAPP_APPOINTMENT_TEMPLATE="",
        ):
            with self.assertRaises(WhatsAppAPIError):
                send_template_message("+59168000000", "template", "es", ["Ana"])

    @override_settings(
        WHATSAPP_API_VERSION="v25.0",
        WHATSAPP_PHONE_NUMBER_ID="test-number-id",
        WHATSAPP_ACCESS_TOKEN="test-access-token",
        WHATSAPP_APPOINTMENT_TEMPLATE="appointment_reminder",
        WHATSAPP_APP_SECRET="",
        WHATSAPP_WEBHOOK_VERIFY_TOKEN="",
    )
    def test_whatsapp_sending_readiness_is_separate_from_webhook_setup(self):
        config = WhatsAppConfiguration.from_settings()
        self.assertTrue(config.api_ready)
        self.assertFalse(config.webhook_ready)

    def test_appointment_reminder_requires_consent_and_records_meta_id(self):
        self.patient.phone = "68000000"
        self.patient.save(update_fields=("phone",))
        appointment = Appointment.objects.create(
            patient=self.patient,
            dentist=self.dentist,
            scheduled_at=timezone.now() + timedelta(days=2),
            reason="Control",
            created_by=self.receptionist,
        )
        request = type("Request", (), {"user": self.receptionist})()
        with self.assertRaises(WhatsAppAPIError) as error:
            send_appointment_reminder(request, appointment)
        self.assertEqual(error.exception.code, "no_consent")
        WhatsAppConsent.objects.create(
            patient=self.patient,
            consented=True,
            recorded_by=self.receptionist,
        )
        with patch("whatsapp.services.send_template_message", return_value="wamid.test-123"):
            message = send_appointment_reminder(request, appointment)
        self.assertEqual(message.status, WhatsAppMessage.Status.SENT)
        self.assertEqual(message.external_id, "wamid.test-123")
        self.assertEqual(message.phone_number, "+59168000000")

    @override_settings(
        WHATSAPP_APP_SECRET="test-app-secret",
        WHATSAPP_WEBHOOK_VERIFY_TOKEN="test-verify-token",
    )
    def test_whatsapp_webhook_verification_and_signature(self):
        verified = self.client.get(
            reverse("whatsapp_webhook"),
            {
                "hub.mode": "subscribe",
                "hub.verify_token": "test-verify-token",
                "hub.challenge": "abc123",
            },
        )
        self.assertEqual(verified.status_code, 200)
        self.assertEqual(verified.content, b"abc123")
        body = json.dumps({"entry": []}).encode()
        signature = "sha256=" + hmac.new(
            b"test-app-secret", body, hashlib.sha256
        ).hexdigest()
        accepted = self.client.post(
            reverse("whatsapp_webhook"),
            data=body,
            content_type="application/json",
            HTTP_X_HUB_SIGNATURE_256=signature,
        )
        rejected = self.client.post(
            reverse("whatsapp_webhook"),
            data=body,
            content_type="application/json",
            HTTP_X_HUB_SIGNATURE_256="sha256=invalid",
        )
        self.assertEqual(accepted.status_code, 200)
        self.assertEqual(rejected.status_code, 403)

    @staticmethod
    def png_upload(name="radiograph.png"):
        image_buffer = io.BytesIO()
        Image.new("RGB", (4, 4), color="white").save(image_buffer, format="PNG")
        return SimpleUploadedFile(name, image_buffer.getvalue(), content_type="image/png")

    @staticmethod
    def jpeg_upload(name="radiograph.jpg"):
        image_buffer = io.BytesIO()
        Image.new("RGB", (4, 4), color="white").save(image_buffer, format="JPEG")
        return SimpleUploadedFile(name, image_buffer.getvalue(), content_type="image/jpeg")

    @staticmethod
    def dicom_upload(name="radiograph.dcm"):
        file_meta = FileMetaDataset()
        file_meta.MediaStorageSOPClassUID = SecondaryCaptureImageStorage
        file_meta.MediaStorageSOPInstanceUID = generate_uid()
        file_meta.TransferSyntaxUID = ExplicitVRLittleEndian
        dataset = FileDataset(
            None,
            {},
            file_meta=file_meta,
            preamble=b"\0" * 128,
        )
        dataset.SOPClassUID = file_meta.MediaStorageSOPClassUID
        dataset.SOPInstanceUID = file_meta.MediaStorageSOPInstanceUID
        dataset.Rows = 4
        dataset.Columns = 4
        dataset.SamplesPerPixel = 1
        dataset.PhotometricInterpretation = "MONOCHROME2"
        dataset.BitsAllocated = 16
        dataset.BitsStored = 16
        dataset.HighBit = 15
        dataset.PixelRepresentation = 0
        dataset.PixelData = np.arange(16, dtype=np.uint16).tobytes()
        image_buffer = io.BytesIO()
        dataset.save_as(image_buffer, enforce_file_format=True)
        return SimpleUploadedFile(
            name,
            image_buffer.getvalue(),
            content_type="application/dicom",
        )

    def test_dentist_can_upload_private_radiograph_to_patient_file(self):
        self.client.force_login(self.dentist)
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                response = self.client.post(
                    reverse("radiograph_upload", args=(self.patient.pk,)),
                    {
                        "radiograph_type": Radiograph.Type.PERIAPICAL,
                        "image": self.png_upload(),
                        "notes": "",
                    },
                )
                self.assertEqual(response.status_code, 302)
                radiograph = Radiograph.objects.get(patient=self.patient)
                self.assertTrue(radiograph.image.storage.exists(radiograph.image.name))
                self.assertEqual(
                    radiograph.analysis_status,
                    Radiograph.AnalysisStatus.WAITING_PROVIDER,
                )
                self.assertEqual(radiograph.file_format, Radiograph.FileFormat.PNG)
                image_response = self.client.get(
                    reverse("radiograph_image", args=(radiograph.pk,))
                )
                self.assertEqual(image_response.status_code, 200)
                self.assertEqual(image_response["Cache-Control"], "private, no-store")
                image_response.close()

    def test_archiving_radiograph_preserves_file_and_blocks_direct_access(self):
        self.client.force_login(self.dentist)
        self.patient.assigned_dentists.add(self.dentist)
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                radiograph = Radiograph.objects.create(
                    patient=self.patient,
                    image=self.png_upload(),
                    file_format=Radiograph.FileFormat.PNG,
                    radiograph_type=Radiograph.Type.PERIAPICAL,
                    uploaded_by=self.dentist,
                )
                review = RadiographReview.objects.create(
                    radiograph=radiograph,
                    reviewed_by=self.dentist,
                    no_caries_observed=True,
                )
                image_path = radiograph.image.name
                storage = radiograph.image.storage

                response = self.client.post(
                    reverse("radiograph_delete", args=(radiograph.pk,)),
                    {"confirm_archive": "on"},
                )
                self.assertEqual(response.status_code, 302)
                radiograph.refresh_from_db()
                self.assertTrue(radiograph.is_archived)
                self.assertTrue(storage.exists(image_path))
                self.assertTrue(RadiographReview.objects.filter(pk=review.pk).exists())
                self.assertEqual(
                    self.client.get(reverse("radiograph_image", args=(radiograph.pk,))).status_code,
                    404,
                )

    def test_dicom_is_validated_stored_and_served_as_preview_and_original(self):
        self.client.force_login(self.dentist)
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                response = self.client.post(
                    reverse("radiograph_upload", args=(self.patient.pk,)),
                    {
                        "radiograph_type": Radiograph.Type.PERIAPICAL,
                        "image": self.dicom_upload(),
                        "notes": "",
                    },
                )
                if response.status_code != 302:
                    self.fail(response.context["form"].errors.as_json())
                radiograph = Radiograph.objects.get(patient=self.patient)
                self.assertEqual(radiograph.file_format, Radiograph.FileFormat.DICOM)
                self.assertTrue(radiograph.image.name.endswith(".dcm"))
                preview_response = self.client.get(
                    reverse("radiograph_image", args=(radiograph.pk,))
                )
                self.assertEqual(preview_response.status_code, 200)
                self.assertEqual(preview_response["Content-Type"], "image/png")
                with Image.open(io.BytesIO(preview_response.content)) as preview:
                    self.assertEqual(preview.size, (4, 4))
                original_response = self.client.get(
                    reverse("radiograph_download", args=(radiograph.pk,))
                )
                self.assertEqual(original_response.status_code, 200)
                self.assertEqual(original_response["Content-Type"], "application/dicom")
                self.assertIn("attachment", original_response["Content-Disposition"])
                preview_response.close()
                original_response.close()

    def test_radiograph_viewer_shows_predictions_and_requires_manual_fdi_assignment(self):
        self.client.force_login(self.dentist)
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                radiograph = Radiograph.objects.create(
                    patient=self.patient,
                    image=self.png_upload(),
                    file_format=Radiograph.FileFormat.PNG,
                    radiograph_type=Radiograph.Type.PERIAPICAL,
                    uploaded_by=self.dentist,
                    analysis_status=Radiograph.AnalysisStatus.COMPLETED,
                    analysis_predictions=[
                        {"class": "possible_caries", "confidence": 0.91,
                         "box": {"x": 12, "y": 16, "width": 6, "height": 8}}
                    ],
                    analysis_model_id="prueba/1",
                    analyzed_at=timezone.now(),
                )
                response = self.client.get(reverse("radiograph_detail", args=(radiograph.pk,)))
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, "Visor radiográfico")
                self.assertContains(response, "Possible caries")
                self.assertContains(response, "Modelo:")
                self.assertContains(response, "no identifica ni asigna automáticamente")

    def test_jpeg_upload_is_recognized_and_saved_with_safe_extension(self):
        self.client.force_login(self.dentist)
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                response = self.client.post(
                    reverse("radiograph_upload", args=(self.patient.pk,)),
                    {
                        "radiograph_type": Radiograph.Type.PERIAPICAL,
                        "image": self.jpeg_upload(),
                        "notes": "",
                    },
                )
                self.assertEqual(response.status_code, 302)
                radiograph = Radiograph.objects.get(patient=self.patient)
                self.assertEqual(radiograph.file_format, Radiograph.FileFormat.JPEG)
                self.assertTrue(radiograph.image.name.endswith(".jpg"))

    def test_radiograph_upload_rejects_non_image_files(self):
        self.client.force_login(self.dentist)
        response = self.client.post(
            reverse("radiograph_upload", args=(self.patient.pk,)),
            {
                "radiograph_type": Radiograph.Type.PERIAPICAL,
                "image": SimpleUploadedFile(
                    "fake.jpg", b"not an image", content_type="image/jpeg"
                ),
                "notes": "",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Radiograph.objects.count(), 0)

    def test_radiograph_upload_rejects_malformed_dicom(self):
        self.client.force_login(self.dentist)
        malformed_dicom = b"\0" * 128 + b"DICM" + b"invalid"
        response = self.client.post(
            reverse("radiograph_upload", args=(self.patient.pk,)),
            {
                "radiograph_type": Radiograph.Type.PERIAPICAL,
                "image": SimpleUploadedFile(
                    "broken.dcm", malformed_dicom, content_type="application/dicom"
                ),
                "notes": "",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Radiograph.objects.count(), 0)

    def test_roboflow_provider_posts_image_to_configured_model_with_bearer_auth(self):
        image_bytes = self.jpeg_upload().read()
        with override_settings(
            ROBOFLOW_API_KEY="test-private-key",
            ROBOFLOW_MODEL_ID="clinic-caries/3",
        ):
            request_capture = {}

            def fake_urlopen(request, timeout):
                request_capture["request"] = request
                request_capture["timeout"] = timeout
                return io.BytesIO(
                    json.dumps(
                        {
                            "predictions": [
                                {
                                    "class": "possible_caries",
                                    "confidence": 0.87,
                                    "x": 12,
                                    "y": 14,
                                    "width": 4,
                                    "height": 6,
                                }
                            ]
                        }
                    ).encode()
                )

            with tempfile.TemporaryDirectory() as media_root:
                with override_settings(MEDIA_ROOT=media_root):
                    radiograph = Radiograph.objects.create(
                        patient=self.patient,
                        image=SimpleUploadedFile(
                            "private-xray.png", image_bytes, content_type="image/png"
                        ),
                        file_format=Radiograph.FileFormat.PNG,
                        radiograph_type=Radiograph.Type.PERIAPICAL,
                        uploaded_by=self.dentist,
                    )
                    with patch("ai_integration.roboflow.urllib.request.urlopen", fake_urlopen):
                        predictions = RoboflowProvider().analyze_radiograph(radiograph)

            request = request_capture["request"]
            self.assertEqual(request.full_url, "https://serverless.roboflow.com/clinic-caries/3")
            self.assertEqual(request.get_header("Authorization"), "Bearer test-private-key")
            self.assertEqual(request_capture["timeout"], 30)
            request_image = base64.b64decode(request.data)
            self.assertTrue(request_image.startswith(b"\x89PNG\r\n\x1a\n"))
            with Image.open(io.BytesIO(request_image)) as sanitized_image:
                self.assertEqual(sanitized_image.getpixel((0, 0)), (255, 255, 255))
            self.assertEqual(predictions[0]["class"], "possible_caries")
            self.assertAlmostEqual(predictions[0]["confidence"], 0.87)
            self.assertEqual(predictions[0]["box"]["x"], 12)

    def test_roboflow_segmentation_contours_are_validated_for_the_viewer(self):
        predictions = _validated_predictions(
            {"predictions": [{
                "class": "caries",
                "confidence": 0.81,
                "points": [{"x": 4, "y": 7}, {"x": 12, "y": 8}, {"x": 8, "y": 16}],
            }]}
        )
        self.assertEqual(predictions[0]["polygon"], [[4.0, 7.0], [12.0, 8.0], [8.0, 16.0]])
        with self.assertRaises(RoboflowInferenceError):
            _validated_predictions(
                {"predictions": [{"class": "caries", "confidence": 0.81, "points": [{"x": "bad", "y": 2}] * 3}]}
            )

    @override_settings(
        ROBOFLOW_API_KEY="test-private-key",
        ROBOFLOW_MODEL_ID="clinic-caries/3",
    )
    def test_roboflow_analysis_requires_explicit_external_patient_consent(self):
        self.client.force_login(self.dentist)
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                radiograph = Radiograph.objects.create(
                    patient=self.patient,
                    image=self.png_upload(),
                    file_format=Radiograph.FileFormat.PNG,
                    radiograph_type=Radiograph.Type.PERIAPICAL,
                    uploaded_by=self.dentist,
                )
                with patch.object(RoboflowProvider, "analyze_radiograph") as analyze:
                    response = self.client.post(
                        reverse("radiograph_analyze", args=(radiograph.pk,)),
                    )
                self.assertEqual(response.status_code, 302)
                analyze.assert_not_called()
                radiograph.refresh_from_db()
                self.assertEqual(
                    radiograph.analysis_status,
                    Radiograph.AnalysisStatus.WAITING_PROVIDER,
                )

    @override_settings(
        ROBOFLOW_API_KEY="test-private-key",
        ROBOFLOW_MODEL_ID="clinic-caries/3",
    )
    def test_roboflow_analysis_is_blocked_until_the_radiograph_viewer_is_opened(self):
        self.client.force_login(self.dentist)
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                radiograph = Radiograph.objects.create(
                    patient=self.patient,
                    image=self.png_upload(),
                    file_format=Radiograph.FileFormat.PNG,
                    radiograph_type=Radiograph.Type.PERIAPICAL,
                    uploaded_by=self.dentist,
                )
                AITransferConsent.objects.create(
                    patient=self.patient,
                    action=AITransferConsent.Action.GRANT,
                    recorded_by=self.dentist,
                )
                with patch.object(RoboflowProvider, "analyze_radiograph") as analyze:
                    response = self.client.post(
                        reverse("radiograph_analyze", args=(radiograph.pk,)),
                        {"confirm_external_consent": "on"},
                    )
                self.assertRedirects(response, reverse("radiograph_list", args=(self.patient.pk,)))
                analyze.assert_not_called()
                radiograph.refresh_from_db()
                self.assertEqual(radiograph.analysis_status, Radiograph.AnalysisStatus.WAITING_PROVIDER)

    @override_settings(
        ROBOFLOW_API_KEY="test-private-key",
        ROBOFLOW_MODEL_ID="clinic-caries/3",
        RADIOGRAPH_AI_PROVIDER="roboflow",
    )
    def test_roboflow_analysis_saves_confirmed_experimental_results(self):
        self.client.force_login(self.dentist)
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                radiograph = Radiograph.objects.create(
                    patient=self.patient,
                    image=self.png_upload(),
                    file_format=Radiograph.FileFormat.PNG,
                    radiograph_type=Radiograph.Type.PERIAPICAL,
                    uploaded_by=self.dentist,
                )
                AITransferConsent.objects.create(
                    patient=self.patient,
                    action=AITransferConsent.Action.GRANT,
                    recorded_by=self.dentist,
                )
                predictions = [{"class": "possible_caries", "confidence": 0.91}]
                with patch.object(
                    RoboflowProvider,
                    "analyze_radiograph",
                    return_value=predictions,
                ) as analyze:
                    self.client.get(reverse("radiograph_detail", args=(radiograph.pk,)))
                    response = self.client.post(
                        reverse("radiograph_analyze", args=(radiograph.pk,)),
                        {"confirm_external_consent": "on"},
                    )
                self.assertEqual(response.status_code, 302)
                analyze.assert_called_once()
                radiograph.refresh_from_db()
                self.assertEqual(
                    radiograph.analysis_status,
                    Radiograph.AnalysisStatus.COMPLETED,
                )
                self.assertEqual(radiograph.analysis_predictions, predictions)
                self.assertEqual(radiograph.analysis_model_id, "clinic-caries/3")
                self.assertIsNotNone(radiograph.analyzed_at)
                self.assertTrue(
                    AuditEvent.objects.filter(
                        action="radiograph.ai_authorized_attempt",
                        resource_id=str(radiograph.pk),
                    ).exists()
                )
                page = self.client.get(reverse("radiograph_detail", args=(radiograph.pk,)))
                self.assertContains(page, "Possible caries")
                self.assertContains(page, "Los señalamientos son experimentales y no son diagnósticos")
                self.assertContains(
                    page,
                    reverse("radiograph_report", args=(radiograph.pk,)),
                )

    def test_dentist_can_download_private_pdf_report_for_completed_analysis(self):
        self.client.force_login(self.dentist)
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                radiograph = Radiograph.objects.create(
                    patient=self.patient,
                    image=self.png_upload(),
                    file_format=Radiograph.FileFormat.PNG,
                    radiograph_type=Radiograph.Type.PERIAPICAL,
                    analysis_status=Radiograph.AnalysisStatus.COMPLETED,
                    analysis_predictions=[
                        {
                            "class": "possible_caries",
                            "confidence": 0.91,
                            "box": {"x": 12, "y": 14, "width": 4, "height": 6},
                        }
                    ],
                    analysis_model_id="clinic-caries/3",
                    analyzed_at=timezone.now(),
                    uploaded_by=self.dentist,
                )
                response = self.client.get(
                    reverse("radiograph_report", args=(radiograph.pk,))
                )
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response["Content-Type"], "application/pdf")
                self.assertIn("attachment", response["Content-Disposition"])
                self.assertEqual(response["Cache-Control"], "private, no-store")
                self.assertTrue(response.content.startswith(b"%PDF-"))
                self.assertTrue(response.content.rstrip().endswith(b"%%EOF"))
                self.assertTrue(
                    AuditEvent.objects.filter(
                        action="radiograph.report_downloaded",
                        resource_id=str(radiograph.pk),
                    ).exists()
                )

    @override_settings(ANTHROPIC_API_KEY="test-anthropic-key")
    def test_claude_report_provider_sends_only_non_identifying_model_findings(self):
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                radiograph = Radiograph.objects.create(
                    patient=self.patient,
                    image=self.png_upload(),
                    file_format=Radiograph.FileFormat.PNG,
                    radiograph_type=Radiograph.Type.PERIAPICAL,
                    analysis_status=Radiograph.AnalysisStatus.COMPLETED,
                    analysis_predictions=[
                        {"class": "possible_caries", "confidence": 0.9}
                    ],
                    analyzed_at=timezone.now(),
                    uploaded_by=self.dentist,
                )
                generated = {
                    "descripcion_radiografica": "Texto de apoyo.",
                    "hallazgos_patologicos": "Señalamiento no confirmado.",
                    "diagnostico_presuntivo": "Pendiente de valoración profesional.",
                    "plan_de_tratamiento": "Pendiente del odontólogo.",
                    "observaciones": "Revisar la imagen original.",
                }
                response_mock = patch(
                    "ai_integration.anthropic.urllib.request.urlopen"
                )
                with response_mock as urlopen:
                    urlopen.return_value.__enter__.return_value.read.return_value = (
                        json.dumps(
                            {
                                "content": [
                                    {"type": "text", "text": json.dumps(generated)}
                                ]
                            }
                        ).encode("utf-8")
                    )
                    result = AnthropicReportProvider().generate_clinical_text(radiograph)

                request = urlopen.call_args.args[0]
                payload = json.loads(request.data.decode("utf-8"))
                self.assertEqual(result, generated)
                self.assertEqual(request.get_header("X-api-key"), "test-anthropic-key")
                self.assertNotIn(self.patient.first_name, payload["messages"][0]["content"])
                self.assertNotIn(self.patient.document_number, payload["messages"][0]["content"])

    @override_settings(ANTHROPIC_API_KEY="test-anthropic-key")
    def test_claude_report_requires_external_consent(self):
        self.client.force_login(self.dentist)
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                radiograph = Radiograph.objects.create(
                    patient=self.patient,
                    image=self.png_upload(),
                    file_format=Radiograph.FileFormat.PNG,
                    radiograph_type=Radiograph.Type.PERIAPICAL,
                    analysis_status=Radiograph.AnalysisStatus.COMPLETED,
                    analysis_predictions=[],
                    analyzed_at=timezone.now(),
                    uploaded_by=self.dentist,
                )
                with patch.object(AnthropicReportProvider, "generate_clinical_text") as generate:
                    response = self.client.post(
                        reverse("radiograph_report", args=(radiograph.pk,)),
                        {},
                    )
                self.assertEqual(response.status_code, 302)
                generate.assert_not_called()

    def test_pdf_report_is_unavailable_without_a_completed_analysis(self):
        self.client.force_login(self.dentist)
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                radiograph = Radiograph.objects.create(
                    patient=self.patient,
                    image=self.png_upload(),
                    file_format=Radiograph.FileFormat.PNG,
                    radiograph_type=Radiograph.Type.PERIAPICAL,
                    uploaded_by=self.dentist,
                )
                response = self.client.get(
                    reverse("radiograph_report", args=(radiograph.pk,))
                )
                self.assertEqual(response.status_code, 404)

    def test_dentist_can_mark_caries_and_save_separate_training_permission(self):
        self.client.force_login(self.dentist)
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                radiograph = Radiograph.objects.create(
                    patient=self.patient,
                    image=self.png_upload(),
                    file_format=Radiograph.FileFormat.PNG,
                    radiograph_type=Radiograph.Type.PERIAPICAL,
                    uploaded_by=self.dentist,
                )
                response = self.client.post(
                    reverse("radiograph_review", args=(radiograph.pk,)),
                    {
                        "caries_polygons": json.dumps(
                            [[[0.1, 0.1], [0.3, 0.1], [0.2, 0.3]]]
                        ),
                        "training_consent_confirmed": "on",
                        "training_image_clear": "on",
                    },
                )
                self.assertEqual(response.status_code, 302)
                review = RadiographReview.objects.get(radiograph=radiograph)
                self.assertEqual(len(review.caries_polygons), 1)
                self.assertFalse(review.no_caries_observed)
                self.assertTrue(review.training_consent_confirmed)
                self.assertTrue(review.training_image_clear)
                self.assertIsNotNone(review.training_consent_at)

    def test_review_requires_an_explicit_positive_or_negative_clinical_label(self):
        self.client.force_login(self.dentist)
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                radiograph = Radiograph.objects.create(
                    patient=self.patient,
                    image=self.png_upload(),
                    file_format=Radiograph.FileFormat.PNG,
                    radiograph_type=Radiograph.Type.PERIAPICAL,
                    uploaded_by=self.dentist,
                )
                response = self.client.post(
                    reverse("radiograph_review", args=(radiograph.pk,)),
                    {
                        "caries_polygons": "[]",
                        "training_consent_confirmed": "on",
                        "training_image_clear": "on",
                    },
                )
                self.assertEqual(response.status_code, 200)
                self.assertFalse(
                    RadiographReview.objects.filter(radiograph=radiograph).exists()
                )
                self.assertContains(response, "Marca las zonas observadas")

    def test_training_export_contains_only_consented_deidentified_coco_cases(self):
        self.client.force_login(self.dentist)
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                positive = Radiograph.objects.create(
                    patient=self.patient,
                    image=self.png_upload("positive.png"),
                    file_format=Radiograph.FileFormat.PNG,
                    radiograph_type=Radiograph.Type.PERIAPICAL,
                    uploaded_by=self.dentist,
                )
                negative = Radiograph.objects.create(
                    patient=self.patient,
                    image=self.png_upload("negative.png"),
                    file_format=Radiograph.FileFormat.PNG,
                    radiograph_type=Radiograph.Type.BITEWING,
                    uploaded_by=self.dentist,
                )
                not_consented = Radiograph.objects.create(
                    patient=self.patient,
                    image=self.png_upload("private.png"),
                    file_format=Radiograph.FileFormat.PNG,
                    radiograph_type=Radiograph.Type.PERIAPICAL,
                    uploaded_by=self.dentist,
                )
                RadiographReview.objects.create(
                    radiograph=positive,
                    reviewed_by=self.dentist,
                    caries_polygons=[
                        [[0.1, 0.1], [0.3, 0.1], [0.2, 0.3]]
                    ],
                    training_consent_confirmed=True,
                    training_image_clear=True,
                    training_consent_at=timezone.now(),
                )
                RadiographReview.objects.create(
                    radiograph=negative,
                    reviewed_by=self.dentist,
                    no_caries_observed=True,
                    training_consent_confirmed=True,
                    training_image_clear=True,
                    training_consent_at=timezone.now(),
                )
                RadiographReview.objects.create(
                    radiograph=not_consented,
                    reviewed_by=self.dentist,
                    caries_polygons=[
                        [[0.2, 0.2], [0.4, 0.2], [0.3, 0.4]]
                    ],
                    training_consent_confirmed=False,
                    training_image_clear=True,
                )

                response = self.client.post(
                    reverse("radiograph_training_export"),
                    {"patient_pk": self.patient.pk, "confirm_export": "on"},
                )
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response["Content-Type"], "application/zip")
                self.assertEqual(response["Cache-Control"], "private, no-store")
                with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
                    self.assertEqual(
                        archive.namelist(),
                        [
                            "images/case_00001.png",
                            "images/case_00002.png",
                            "_annotations.coco.json",
                        ],
                    )
                    dataset = json.loads(archive.read("_annotations.coco.json"))
                self.assertEqual(len(dataset["images"]), 2)
                self.assertEqual(len(dataset["annotations"]), 1)
                self.assertEqual(dataset["categories"][0]["name"], "caries")
                self.assertEqual(
                    dataset["annotations"][0]["segmentation"],
                    [[0.4, 0.4, 1.2, 0.4, 0.8, 1.2]],
                )
                exported_metadata = json.dumps(dataset)
                self.assertNotIn("TEST-001", exported_metadata)
                self.assertNotIn("Paciente", exported_metadata)
                self.assertTrue(
                    AuditEvent.objects.filter(
                        action="radiograph.training_dataset_exported"
                    ).exists()
                )

    def test_training_export_requires_consent_and_clear_image_confirmation(self):
        self.client.force_login(self.dentist)
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                radiograph = Radiograph.objects.create(
                    patient=self.patient,
                    image=self.png_upload(),
                    file_format=Radiograph.FileFormat.PNG,
                    radiograph_type=Radiograph.Type.PERIAPICAL,
                    uploaded_by=self.dentist,
                )
                RadiographReview.objects.create(
                    radiograph=radiograph,
                    reviewed_by=self.dentist,
                    no_caries_observed=True,
                    training_consent_confirmed=True,
                    training_image_clear=False,
                    training_consent_at=timezone.now(),
                )
                response = self.client.post(
                    reverse("radiograph_training_export"),
                    {"patient_pk": self.patient.pk, "confirm_export": "on"},
                )
                self.assertEqual(response.status_code, 302)
                self.assertEqual(RadiographReview.objects.count(), 1)

    @override_settings(ROBOFLOW_API_KEY="", ROBOFLOW_MODEL_ID="", RADIOGRAPH_AI_PROVIDER="roboflow")
    def test_roboflow_analysis_reports_missing_configuration_without_sending(self):
        self.client.force_login(self.dentist)
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                radiograph = Radiograph.objects.create(
                    patient=self.patient,
                    image=self.png_upload(),
                    file_format=Radiograph.FileFormat.PNG,
                    radiograph_type=Radiograph.Type.PERIAPICAL,
                    uploaded_by=self.dentist,
                )
                AITransferConsent.objects.create(
                    patient=self.patient,
                    action=AITransferConsent.Action.GRANT,
                    recorded_by=self.dentist,
                )
                with patch.object(RoboflowProvider, "analyze_radiograph") as analyze:
                    self.client.get(reverse("radiograph_detail", args=(radiograph.pk,)))
                    response = self.client.post(
                        reverse("radiograph_analyze", args=(radiograph.pk,)),
                        {"confirm_external_consent": "on"},
                    )
                self.assertEqual(response.status_code, 302)
                analyze.assert_not_called()
                radiograph.refresh_from_db()
                self.assertEqual(
                    radiograph.analysis_status,
                    Radiograph.AnalysisStatus.WAITING_PROVIDER,
                )

    def test_receptionist_cannot_read_private_radiograph_files(self):
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                radiograph = Radiograph.objects.create(
                    patient=self.patient,
                    image=self.png_upload(),
                    radiograph_type=Radiograph.Type.PERIAPICAL,
                    uploaded_by=self.dentist,
                )
                self.client.force_login(self.receptionist)
                response = self.client.get(
                    reverse("radiograph_image", args=(radiograph.pk,))
                )
                self.assertEqual(response.status_code, 403)
                download_response = self.client.get(
                    reverse("radiograph_download", args=(radiograph.pk,))
                )
                self.assertEqual(download_response.status_code, 403)

    def test_receptionist_cannot_open_private_radiograph_viewer(self):
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                radiograph = Radiograph.objects.create(
                    patient=self.patient,
                    image=self.png_upload(),
                    file_format=Radiograph.FileFormat.PNG,
                    radiograph_type=Radiograph.Type.PERIAPICAL,
                    uploaded_by=self.dentist,
                )
                self.client.force_login(self.receptionist)
                response = self.client.get(reverse("radiograph_detail", args=(radiograph.pk,)))
                self.assertEqual(response.status_code, 403)
                report_response = self.client.get(
                    reverse("radiograph_report", args=(radiograph.pk,))
                )
                self.assertEqual(report_response.status_code, 403)
                review_response = self.client.get(
                    reverse("radiograph_review", args=(radiograph.pk,))
                )
                self.assertEqual(review_response.status_code, 403)
                export_response = self.client.post(
                    reverse("radiograph_training_export"),
                    {"patient_pk": self.patient.pk, "confirm_export": "on"},
                )
                self.assertEqual(export_response.status_code, 403)

    @override_settings(
        WHATSAPP_APP_SECRET="test-app-secret",
        WHATSAPP_WEBHOOK_VERIFY_TOKEN="test-verify-token",
    )
    def test_whatsapp_opt_out_revokes_patient_consent(self):
        self.patient.phone = "68000000"
        self.patient.save(update_fields=("phone",))
        WhatsAppConsent.objects.create(
            patient=self.patient,
            consented=True,
            recorded_by=self.receptionist,
        )
        payload = {
            "entry": [
                {
                    "changes": [
                        {
                            "value": {
                                "messages": [
                                    {
                                        "id": "wamid.opt-out",
                                        "from": "59168000000",
                                        "type": "text",
                                        "text": {"body": "BAJA"},
                                    }
                                ]
                            }
                        }
                    ]
                }
            ]
        }
        body = json.dumps(payload).encode()
        signature = "sha256=" + hmac.new(
            b"test-app-secret", body, hashlib.sha256
        ).hexdigest()
        response = self.client.post(
            reverse("whatsapp_webhook"),
            data=body,
            content_type="application/json",
            HTTP_X_HUB_SIGNATURE_256=signature,
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(
            self.patient.whatsapp_consents.order_by("-recorded_at", "-pk").first().consented
        )

    @override_settings(FHIR_API_BEARER_TOKEN="test-fhir-secret", FHIR_API_USER_ID="")
    def test_fhir_api_requires_configured_account_and_token(self):
        response = self.client.get(reverse("fhir-metadata"))
        self.assertEqual(response.status_code, 503)

    @override_settings(FHIR_API_BEARER_TOKEN="test-fhir-secret", FHIR_API_USER_ID="1")
    def test_fhir_patient_read_is_authenticated_scoped_and_audited(self):
        with override_settings(FHIR_API_USER_ID=str(self.dentist.pk)):
            response = self.client.get(
                reverse("fhir-search", kwargs={"resource_type": "Patient"}),
                HTTP_AUTHORIZATION="Bearer test-fhir-secret",
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/fhir+json; charset=utf-8")
        self.assertEqual(response.json()["resourceType"], "Bundle")
        self.assertEqual(response.json()["entry"][0]["resource"]["resourceType"], "Patient")
        self.assertTrue(AuditEvent.objects.filter(action="fhir.read", resource_type="Patient").exists())
        private_patient = Patient.objects.create(
            first_name="No asignado",
            last_name="Prueba",
            document_number="TEST-PRIVATE-FHIR",
            created_by=self.receptionist,
        )
        with override_settings(FHIR_API_USER_ID=str(self.dentist.pk)):
            private_read = self.client.get(
                reverse("fhir-read", kwargs={"resource_type": "Patient", "resource_id": private_patient.pk}),
                HTTP_AUTHORIZATION="Bearer test-fhir-secret",
            )
        self.assertEqual(private_read.status_code, 404)
        denied = self.client.get(
            reverse("fhir-search", kwargs={"resource_type": "Patient"}),
            HTTP_AUTHORIZATION="Bearer wrong-token",
        )
        self.assertEqual(denied.status_code, 401)

    @override_settings(FHIR_API_BEARER_TOKEN="test-fhir-secret", FHIR_API_USER_ID="1")
    def test_fhir_api_rejects_write_methods(self):
        response = self.client.post(
            reverse("fhir-search", kwargs={"resource_type": "Patient"}),
            HTTP_AUTHORIZATION="Bearer test-fhir-secret",
        )
        self.assertEqual(response.status_code, 405)
        self.assertEqual(response["Allow"], "GET")

    def test_ai_transfer_consent_grant_and_revocation_are_persisted(self):
        self.client.force_login(self.dentist)
        url = reverse("ai_transfer_consent", args=(self.patient.pk,))
        granted = self.client.post(url, {"confirm_documented_consent": "on", "action": "grant"})
        self.assertEqual(granted.status_code, 302)
        consent = AITransferConsent.objects.filter(patient=self.patient).first()
        self.assertEqual(consent.action, AITransferConsent.Action.GRANT)
        with self.assertRaises(ValueError):
            consent.save()
        with self.assertRaises(ValueError):
            AITransferConsent.objects.filter(pk=consent.pk).update(purpose="changed")
        revoked = self.client.post(url, {"confirm_documented_consent": "on", "action": "revoke"})
        self.assertEqual(revoked.status_code, 302)
        consent.refresh_from_db()
        latest = AITransferConsent.objects.filter(patient=self.patient).first()
        self.assertEqual(latest.action, AITransferConsent.Action.REVOKE)
        self.assertTrue(AuditEvent.objects.filter(action="ai_transfer_consent.revoked").exists())
