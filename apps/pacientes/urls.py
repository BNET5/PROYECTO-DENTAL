from django.urls import path
from .views import PacienteListView, PacienteCreateView, PacienteDetailView, PacientePDFView, PacienteUpdateView, PacienteDeleteView

urlpatterns = [
    path('', PacienteListView.as_view(), name='paciente_list'),
    path('nuevo/', PacienteCreateView.as_view(), name='paciente_create'),
    path('<int:pk>/', PacienteDetailView.as_view(), name='paciente_detail'),
    path('<int:pk>/editar/', PacienteUpdateView.as_view(), name='paciente_edit'),
    path('<int:pk>/eliminar/', PacienteDeleteView.as_view(), name='paciente_delete'),
    path('<int:pk>/pdf/', PacientePDFView.as_view(), name='paciente_pdf'),
]
