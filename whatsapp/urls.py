from django.urls import path

from whatsapp import views

urlpatterns = [
    path("", views.whatsapp_dashboard, name="whatsapp_dashboard"),
    path("patients/<int:patient_pk>/consent/", views.record_whatsapp_consent, name="whatsapp_consent"),
    path("webhook/", views.whatsapp_webhook, name="whatsapp_webhook"),
]
