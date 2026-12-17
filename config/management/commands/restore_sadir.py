import base64
import os
import shutil
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from django.apps import apps
from django.conf import settings
from django.core.management import BaseCommand, call_command
from django.core.management.base import CommandError
from django.db import connection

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
            sqlite_path = extracted_path / "database.sqlite3"
            if fixture_path.is_file():
                try:
                    call_command("loaddata", str(fixture_path), verbosity=0)
                except Exception as error:
                    raise CommandError(f"No se pudo restaurar la base de datos: {error}") from error
            elif sqlite_path.is_file():
                self._restore_sqlite(sqlite_path)
            else:
                raise CommandError("El respaldo no contiene database.json ni database.sqlite3.")

            media_root = Path(settings.PRIVATE_MEDIA_ROOT)
            media_root.mkdir(parents=True, exist_ok=True)
            for source in extracted_path.rglob("*"):
                if source.is_file() and source not in {fixture_path, sqlite_path}:
                    relative = source.relative_to(extracted_path)
                    destination = (media_root / relative).resolve()
                    if not destination.is_relative_to(media_root.resolve()):
                        raise CommandError("El respaldo contiene una ruta fuera de private_media.")
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(source, destination)

        self.stdout.write(self.style.SUCCESS("Restauración SADiR completada."))

    @staticmethod
    def _restore_sqlite(snapshot_path, target_connection=None):
        target_connection = target_connection or connection
        if target_connection.vendor != "sqlite":
            raise CommandError("Una copia SQLite solo se puede restaurar en una base SQLite.")

        framework_apps = {"admin", "auth", "contenttypes", "sessions"}
        existing_tables = set(target_connection.introspection.table_names())
        for model in apps.get_models():
            if (
                model._meta.app_label not in framework_apps
                and model._meta.db_table in existing_tables
                and model.objects.exists()
            ):
                raise CommandError(
                    "La base destino contiene datos de SADiR; restaura solo sobre una base vacía."
                )

        target_path = Path(target_connection.settings_dict["NAME"]).expanduser().resolve()
        if not target_path.is_file():
            raise CommandError("No existe el archivo de base de datos destino.")
        staged_path = target_path.with_name(f"{target_path.name}.restore-tmp")
        try:
            shutil.copy2(snapshot_path, staged_path)
            target_connection.close()
            os.replace(staged_path, target_path)
        except OSError as error:
            staged_path.unlink(missing_ok=True)
            raise CommandError(f"No se pudo restaurar la base SQLite: {error}") from error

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
