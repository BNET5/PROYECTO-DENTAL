from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.dispatch import receiver

from audit.models import AuditEvent


def client_ip(request):
    if not request:
        return ""
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    return forwarded.split(",")[0].strip() or request.META.get("REMOTE_ADDR", "")


@receiver(user_logged_in)
def audit_login(sender, request, user, **kwargs):
    AuditEvent.objects.create(
        actor=user,
        action="account.login",
        resource_type="account",
        resource_id=str(user.pk),
        outcome="success",
        metadata={"ip": client_ip(request), "username": user.username},
    )


@receiver(user_logged_out)
def audit_logout(sender, request, user, **kwargs):
    AuditEvent.objects.create(
        actor=user,
        action="account.logout",
        resource_type="account",
        resource_id=str(user.pk) if user else "",
        outcome="success",
        metadata={"ip": client_ip(request)},
    )


@receiver(user_login_failed)
def audit_failed_login(sender, credentials, request, **kwargs):
    AuditEvent.objects.create(
        actor=None,
        action="account.login",
        resource_type="account",
        resource_id=str(credentials.get("username", "")),
        outcome="failure",
        metadata={"ip": client_ip(request), "username": str(credentials.get("username", ""))},
    )
