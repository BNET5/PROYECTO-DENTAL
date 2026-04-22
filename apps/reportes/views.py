from django.views.generic import TemplateView, View, ListView
from django.contrib.auth.mixins import LoginRequiredMixin
from apps.pacientes.models import Paciente
from apps.citas.models import Cita
from apps.historias.models import SesionTratamiento, Odontograma
from .models import ReporteClinico
from django.utils import timezone
from django.db.models import Count, Sum
from django.db.models.functions import TruncMonth
import json
from openpyxl import Workbook
from django.http import HttpResponse

class DashboardView(LoginRequiredMixin, TemplateView):
    template_name = 'dashboard/index.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        today = timezone.now().date()
        
        # Estadísticas principales
        context['total_pacientes'] = Paciente.objects.count()
        context['citas_hoy'] = Cita.objects.filter(fecha_hora__date=today).count()
        context['citas_proximas'] = Cita.objects.filter(fecha_hora__date__gte=today, estado='PRO').order_by('fecha_hora')[:5]
        
        # Tratamientos completados este mes
        current_month = timezone.now().month
        context['tratamientos_mes'] = SesionTratamiento.objects.filter(fecha__month=current_month).count()
        
        # Ingresos del mes (Bs.)
        context['ingresos_mes'] = SesionTratamiento.objects.filter(fecha__month=current_month).aggregate(Sum('costo'))['costo__sum'] or 0
        
        # Datos para Gráfico de Citas por Mes (últimos 6 meses)
        last_6_months = Cita.objects.annotate(month=TruncMonth('fecha_hora')).values('month').annotate(count=Count('id')).order_by('month')[:6]
        
        context['chart_labels'] = json.dumps([m['month'].strftime('%b %Y') for m in last_6_months])
        context['chart_data'] = json.dumps([m['count'] for m in last_6_months])
        
        # Distribución por sexo
        sex_dist = Paciente.objects.values('sexo').annotate(count=Count('id'))
        context['sex_labels'] = json.dumps([str(dict(Paciente.Sexo.choices).get(s['sexo'])) for s in sex_dist])
        context['sex_data'] = json.dumps([s['count'] for s in sex_dist])
        
        # Resumen de hallazgos en odontogramas para el dashboard
        context['odonto_hallazgos'] = Odontograma.objects.exclude(estado='SANO').count()
        context['recientes_odonto'] = Odontograma.objects.exclude(estado='SANO').order_by('-fecha')[:5]
        
        # Datos para gráfico de odontogramas
        odonto_stats = Odontograma.objects.exclude(estado='SANO').values('estado').annotate(count=Count('id'))
        context['odonto_chart_labels'] = json.dumps([s['estado'] for s in odonto_stats])
        context['odonto_chart_data'] = json.dumps([s['count'] for s in odonto_stats])
        
        return context

class ReporteListView(LoginRequiredMixin, ListView):
    model = ReporteClinico
    template_name = 'reportes/reporte_list.html'
    context_object_name = 'reportes'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Resumen de Odontogramas para el reporte
        odontogramas_stats = Odontograma.objects.values('estado').annotate(count=Count('id'))
        context['odonto_stats'] = odontogramas_stats
        return context

class ExportPacientesExcelView(LoginRequiredMixin, View):
    def get(self, request, *args, **kwargs):
        wb = Workbook()
        ws = wb.active
        ws.title = "Pacientes"
        
        # Headers
        columns = ['CI', 'Nombre', 'Apellido', 'Edad', 'Sexo', 'Teléfono', 'Email', 'Fecha Registro']
        ws.append(columns)
        
        # Data
        for p in Paciente.objects.all():
            ws.append([
                p.ci, p.nombre, p.apellido, p.edad, p.get_sexo_display(), 
                p.telefono, p.email, p.fecha_registro.strftime('%d/%m/%Y')
            ])
            
        response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        response['Content-Disposition'] = 'attachment; filename=pacientes_clinica.xlsx'
        wb.save(response)
        return response
