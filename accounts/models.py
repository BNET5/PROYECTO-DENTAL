from django.contrib.auth.models import AbstractUser, UserManager as DjangoUserManager
from django.db import models


class UserManager(DjangoUserManager):
    use_in_migrations = True

    def create_superuser(self, username, email=None, password=None, **extra_fields):
        extra_fields.setdefault("role", "administrator")
        return super().create_superuser(username, email, password, **extra_fields)


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMINISTRATOR = "administrator", "Administrador"
        DENTIST = "dentist", "Odontólogo"
        RECEPTIONIST = "receptionist", "Recepcionista"
        STAFF = "staff", "Personal autorizado"

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.STAFF)
    objects = UserManager()

    def __str__(self):
        return self.get_full_name() or self.username
