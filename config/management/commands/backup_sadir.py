import base64
import os
import secrets
import sqlite3
import tempfile
import zipfile
from pathlib import Path

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from django.conf import settings
from django.core.management import BaseCommand, call_command
from django.core.management.base import CommandError
from django.db import connection
from django.utils import timezone

MAGIC = b"SADIRBK1"
CHUNK_SIZE = 1024 * 1024


class Command(BaseCommand):
    help = "Crea una copia cifrada de la base de datos y los archivos clínicos privados."

    def add_arguments(self, parser):
        parser.add_argument("--output", help="Ruta del archivo de respaldo cifrado.")
        parser.add_argument(
            "--generate-key",
            action="store_true",
            help="Genera una clave AES-256 compatible y termina.",
        )

    def handle(self, *args, **options):
        if options["generate_key"]:
            self.stdout.write(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode("ascii"))
            return

        key = self._key()
        timestamp = timezone.now().strftime("%Y%m%d-%H%M%S")
        output_path = Path(options["output"] or (settings.BASE_DIR / "backups" / f"sadir-{timestamp}.sadir"))
        output_path = output_path.expanduser().resolve()
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with tempfile.TemporaryDirectory(prefix="sadir-backup-") as temporary_dir:
            temporary_path = Path(temporary_dir)
            archive_path = temporary_path / "backup.zip"
            try:
                with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as archive:
                    if connection.vendor == "sqlite":
                        snapshot_path = temporary_path / "database.sqlite3"
                        connection.ensure_connection()
                        snapshot = sqlite3.connect(snapshot_path)
                        try:
                            connection.connection.backup(snapshot)
                        finally:
                            snapshot.close()
                        archive.write(snapshot_path, "database.sqlite3")
                    else:
                        fixture_path = temporary_path / "database.json"
                        call_command(
                            "dumpdata",
                            "--natural-foreign",
                            "--natural-primary",
                            "--exclude=contenttypes",
                            "--exclude=auth.permission",
                            "--exclude=sessions",
                            output=str(fixture_path),
                            verbosity=0,
                        )
                        archive.write(fixture_path, "database.json")
                    media_root = Path(settings.PRIVATE_MEDIA_ROOT)
                    if media_root.exists():
                        for file_path in media_root.rglob("*"):
                            if file_path.is_file():
                                archive.write(file_path, file_path.relative_to(media_root).as_posix())
            except Exception as error:
                raise CommandError(f"No se pudo preparar la copia de respaldo: {error}") from error

            nonce = secrets.token_bytes(12)
            encryptor = Cipher(algorithms.AES(key), modes.GCM(nonce)).encryptor()
            try:
                with archive_path.open("rb") as source, output_path.open("xb") as destination:
                    destination.write(MAGIC + nonce)
                    while chunk := source.read(CHUNK_SIZE):
                        destination.write(encryptor.update(chunk))
                    destination.write(encryptor.finalize())
                    destination.write(encryptor.tag)
            except FileExistsError as error:
                raise CommandError(f"El archivo ya existe: {output_path}") from error
            except OSError as error:
                raise CommandError(f"No se pudo escribir el respaldo: {error}") from error

        try:
            os.chmod(output_path, 0o600)
        except OSError:
            pass
        self.stdout.write(self.style.SUCCESS(f"Respaldo cifrado creado: {output_path}"))

    @staticmethod
    def _key():
        encoded_key = os.environ.get("BACKUP_ENCRYPTION_KEY", "").strip()
        if not encoded_key:
            raise CommandError(
                "Configura BACKUP_ENCRYPTION_KEY con una clave generada por "
                "manage.py backup_sadir --generate-key."
            )
        try:
            key = base64.urlsafe_b64decode(encoded_key.encode("ascii"))
        except (ValueError, UnicodeEncodeError) as error:
            raise CommandError("BACKUP_ENCRYPTION_KEY no es válida.") from error
        if len(key) != 32:
            raise CommandError("BACKUP_ENCRYPTION_KEY debe decodificar a 32 bytes.")
        return key
