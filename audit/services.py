from audit.models import AuditEvent


def record_event(request, action, resource_type, resource_id="", outcome="success"):
    user = getattr(request, "user", None)
    actor = user if getattr(user, "is_authenticated", False) else None
    return AuditEvent.objects.create(
        actor=actor,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id or ""),
        outcome=outcome,
    )
