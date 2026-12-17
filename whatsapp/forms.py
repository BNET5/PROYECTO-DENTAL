from django import forms


class WhatsAppConsentForm(forms.Form):
    confirm_consent = forms.BooleanField(
        required=True,
        label="Confirmo que el paciente autorizó recibir recordatorios por WhatsApp.",
    )
