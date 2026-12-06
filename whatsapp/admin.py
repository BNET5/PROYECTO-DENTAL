from django.contrib import admin

from whatsapp.models import WhatsAppConsent, WhatsAppMessage


@admin.register(WhatsAppConsent)
class WhatsAppConsentAdmin(admin.ModelAdmin):
    list_display = ("patient", "consented", "recorded_by", "source", "recorded_at")
    list_filter = ("consented", "source", "recorded_at")
    search_fields = ("patient__first_name", "patient__last_name", "patient__document_number")
    readonly_fields = ("patient", "consented", "recorded_by", "source", "recorded_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(WhatsAppMessage)
class WhatsAppMessageAdmin(admin.ModelAdmin):
    list_display = ("created_at", "patient", "direction", "status", "template_name", "external_id")
    list_filter = ("direction", "status", "created_at")
    search_fields = ("patient__first_name", "patient__last_name", "external_id")
    readonly_fields = (
        "patient",
        "appointment",
        "created_by",
        "direction",
        "status",
        "phone_number",
        "template_name",
        "external_id",
        "error_code",
        "created_at",
        "updated_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
