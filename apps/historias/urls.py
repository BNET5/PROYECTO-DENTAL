from django.urls import path
from .views import HistoriaDetailView, ConsentimientoPDFView, HistoriaRedirectView

urlpatterns = [
    path('<int:pk>/', HistoriaDetailView.as_view(), name='historia_detail'),
    path('redirect/<int:paciente_id>/', HistoriaRedirectView.as_view(), name='historia_redirect'),
    path('consentimiento/<int:pk>/', ConsentimientoPDFView.as_view(), name='consentimiento_pdf'),
]
