from django.urls import path

from odontograms import views

urlpatterns = [
    path("patients/<int:patient_pk>/", views.odontogram_detail, name="odontogram_detail"),
    path("patients/<int:patient_pk>/new/", views.finding_create, name="finding_create"),
    path("patients/<int:patient_pk>/asistente/", views.odontogram_assistant, name="odontogram_assistant"),
]
