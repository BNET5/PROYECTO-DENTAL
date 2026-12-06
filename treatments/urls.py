from django.urls import path

from treatments import views

urlpatterns = [
    path("patients/<int:patient_pk>/", views.treatment_list, name="treatment_list"),
    path("patients/<int:patient_pk>/new/", views.treatment_create, name="treatment_create"),
]
