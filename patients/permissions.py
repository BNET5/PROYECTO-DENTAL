from functools import wraps

from django.core.exceptions import PermissionDenied

from patients.models import Patient


def visible_patients(user):
    patients = Patient.objects.filter(is_active=True)
    if user.is_superuser or user.role == "administrator":
        return patients
    if user.role == "dentist":
        return patients.filter(assigned_dentists=user)
    return patients


def roles_required(*roles):
    def decorator(view_func):
        @wraps(view_func)
        def wrapped(request, *args, **kwargs):
            user = request.user
            if not user.is_authenticated:
                raise PermissionDenied
            if not user.is_superuser and user.role not in roles:
                raise PermissionDenied
            return view_func(request, *args, **kwargs)

        return wrapped

    return decorator
