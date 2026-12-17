import re

from django.core.exceptions import ValidationError
from django.utils.translation import gettext as _


class SADiRPasswordValidator:
    def validate(self, password, user=None):
        missing = []
        if not re.search(r"[A-Z]", password or ""):
            missing.append(_("una letra mayúscula"))
        if not re.search(r"[a-z]", password or ""):
            missing.append(_("una letra minúscula"))
        if not re.search(r"\d", password or ""):
            missing.append(_("un número"))
        if not re.search(r"[^A-Za-z0-9]", password or ""):
            missing.append(_("un símbolo"))
        if missing:
            raise ValidationError(
                _("La contraseña debe incluir: %(requirements)s."),
                code="password_requirements",
                params={"requirements": ", ".join(missing)},
            )

    def get_help_text(self):
        return _(
            "La contraseña debe tener al menos 12 caracteres e incluir "
            "mayúscula, minúscula, número y símbolo."
        )
