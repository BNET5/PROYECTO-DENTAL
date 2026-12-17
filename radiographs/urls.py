from django.urls import path

from radiographs import views
from radiographs.consent_views import ai_transfer_consent

urlpatterns = [
    path("patients/<int:patient_pk>/ai-consent/", ai_transfer_consent, name="ai_transfer_consent"),
    path("patients/<int:patient_pk>/", views.radiograph_list, name="radiograph_list"),
    path("patients/<int:patient_pk>/new/", views.radiograph_upload, name="radiograph_upload"),
    path("image/<int:pk>/", views.radiograph_image, name="radiograph_image"),
    path("visor/<int:pk>/", views.radiograph_detail, name="radiograph_detail"),
    path("file/<int:pk>/", views.radiograph_download, name="radiograph_download"),
    path("report/<int:pk>/", views.radiograph_report, name="radiograph_report"),
    path("review/<int:pk>/", views.radiograph_review, name="radiograph_review"),
    path("training-export/", views.radiograph_training_export, name="radiograph_training_export"),
    path("analyze/<int:pk>/", views.analyze_radiograph, name="radiograph_analyze"),
    path("delete/<int:pk>/", views.radiograph_delete, name="radiograph_delete"),
]
