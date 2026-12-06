from django.contrib import admin

from audit.models import AuditEvent


@admin.register(AuditEvent)
class AuditEventAdmin(admin.ModelAdmin):
    list_display = ("created_at", "actor", "action", "resource_type", "resource_id", "outcome")
    list_filter = ("action", "resource_type", "outcome", "created_at")
    search_fields = ("actor__username", "resource_id")
    readonly_fields = ("actor", "action", "resource_type", "resource_id", "outcome", "metadata", "created_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
