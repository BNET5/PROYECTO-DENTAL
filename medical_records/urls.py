from django.urls import path

from medical_records import views

urlpatterns = [
    path("patients/<int:patient_pk>/", views.record_detail, name="record_detail"),
    path("patients/<int:patient_pk>/edit/", views.record_edit, name="record_edit"),
]
