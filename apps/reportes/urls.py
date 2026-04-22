from django.urls import path
from .views import DashboardView, ExportPacientesExcelView, ReporteListView

urlpatterns = [
    path('dashboard/', DashboardView.as_view(), name='dashboard'),
    path('export/pacientes/', ExportPacientesExcelView.as_view(), name='export_pacientes_excel'),
    path('', ReporteListView.as_view(), name='reporte_dashboard'),
]
