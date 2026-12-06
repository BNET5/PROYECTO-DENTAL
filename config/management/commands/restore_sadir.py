import base64
import os
import shutil
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from django.conf import settings
from django.core.management import BaseCommand, call_command
from django.core.management.base import CommandError

from config.management.commands.backup_sadir import CHUNK_SIZE, MAGIC


class Command(BaseCommand):
    help = "Restaura una copia SADiR cifrada sobre una base de datos vacía y su almacén privado."

    def add_arguments(self, parser):
        parser.add_argument("backup", help="Ruta al archivo .sadir cifrado.")
        parser.add_argument(
            "--confirm-restore",
            action="store_true",
            help="Confirma que se restaurará sobre una base de datos vacía.",
        )

    def handle(self, *args, **options):
        if not options["confirm_restore"]:
            raise CommandError("La restauración requiere --confirm-restore.")
        key = self._key()
        backup_path = Path(options["backup"]).expanduser().resolve()
        if not backup_path.is_file():
            raise CommandError(f"No existe el archivo: {backup_path}")

        with tempfile.TemporaryDirectory(prefix="sadir-restore-") as temporary_dir:
            temporary_path = Path(temporary_dir)
            archive_path = temporary_path / "backup.zip"
            extracted_path = temporary_path / "content"
            try:
                self._decrypt(backup_path, archive_path, key)
                with zipfile.ZipFile(archive_path) as archive:
                    self._validate_members(archive)
                    archive.extractall(extracted_path)
            except (OSError, zipfile.BadZipFile, InvalidTag, ValueError) as error:
                raise CommandError(f"No se pudo validar el respaldo: {error}") from error

            fixture_path = extracted_path / "database.json"
            if not fixture_path.is_file():
                raise CommandError("El respaldo no contiene database.json.")
            try:
                call_command("loaddata", str(fixture_path), verbosity=0)
            except Exception as error:
                raise CommandError(f"No se pudo restaurar la base de datos: {error}") from error

            media_root = Path(settings.PRIVATE_MEDIA_ROOT)
            media_root.mkdir(parents=True, exist_ok=True)
            for source in extracted_path.rglob("*"):
                if source.is_file() and source != fixture_path:
                    relative = source.relative_to(extracted_path)
                    destination = (media_root / relative).resolve()
                    if not destination.is_relative_to(media_root.resolve()):
                        raise CommandError("El respaldo contiene una ruta fuera de private_media.")
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(source, destination)

        self.stdout.write(self.style.SUCCESS("Restauración SADiR completada."))

    @staticmethod
    def _key():
        encoded_key = os.environ.get("BACKUP_ENCRYPTION_KEY", "").strip()
        try:
            key = base64.urlsafe_b64decode(encoded_key.encode("ascii"))
        except (ValueError, UnicodeEncodeError) as error:
            raise CommandError("BACKUP_ENCRYPTION_KEY no es válida.") from error
        if len(key) != 32:
            raise CommandError("BACKUP_ENCRYPTION_KEY debe decodificar a 32 bytes.")
        return key

    @staticmethod
    def _decrypt(source_path, output_path, key):
        with source_path.open("rb") as source:
            header = source.read(len(MAGIC) + 12)
            if len(header) != len(MAGIC) + 12 or not header.startswith(MAGIC):
                raise ValueError("Formato de respaldo SADiR no reconocido.")
            nonce = header[len(MAGIC):]
            source.seek(0, os.SEEK_END)
            file_size = source.tell()
            ciphertext_size = file_size - len(header) - 16
            if ciphertext_size < 0:
                raise ValueError("El archivo de respaldo está incompleto.")
            source.seek(file_size - 16)
            tag = source.read(16)
            source.seek(len(header))
            decryptor = Cipher(algorithms.AES(key), modes.GCM(nonce, tag)).decryptor()
            remaining = ciphertext_size
            with output_path.open("wb") as destination:
                while remaining:
                    chunk = source.read(min(CHUNK_SIZE, remaining))
                    if not chunk:
                        raise ValueError("El archivo de respaldo está truncado.")
                    remaining -= len(chunk)
                    destination.write(decryptor.update(chunk))
                destination.write(decryptor.finalize())

    @staticmethod
    def _validate_members(archive):
        for info in archive.infolist():
            path = PurePosixPath(info.filename)
            if (
                path.is_absolute()
                or ".." in path.parts
                or any(":" in part for part in path.parts)
                or "\\" in info.filename
                or "\x00" in info.filename
            ):
                raise ValueError("El respaldo contiene una ruta inválida.")
