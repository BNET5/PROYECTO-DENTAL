from django.views.generic import DetailView, CreateView, View, RedirectView
from django.contrib.auth.mixins import LoginRequiredMixin
from .models import HistoriaClinica, SesionTratamiento, Odontograma, Anamnesis
from django.template.loader import render_to_string
from django.http import HttpResponse, JsonResponse
from django.utils import timezone
import json
from apps.pacientes.models import Paciente
from django.shortcuts import redirect, get_object_or_404
from django.urls import reverse
from .models import HistoriaClinica, SesionTratamiento, Odontograma, Anamnesis, ProcedimientoEstandar
...
class HistoriaDetailView(LoginRequiredMixin, DetailView):
    model = HistoriaClinica
    template_name = 'historias/historia_detail.html'
    context_object_name = 'historia'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Group odontogram records by tooth and face to get the latest state
        odontogramas = self.object.odontogramas.all().order_by('fecha')
        current_state = {}
        for o in odontogramas:
            if o.pieza_dental not in current_state:
                current_state[o.pieza_dental] = {}
            
            current_state[o.pieza_dental][o.cara] = {
                'estado': o.estado,
                'color': self._get_color_for_estado(o.estado)
            }
        context['odontograma_json'] = json.dumps(current_state)
        # Add standard procedures for the price list
        context['procedimientos_estandar'] = ProcedimientoEstandar.objects.all()
        return context

    def _get_color_for_estado(self, estado):
        colors = {
            'CARIES': '#ff4d4d',         # Rojo
            'OBTURACION': '#4d79ff',     # Azul
            'AUSENTE': '#e0e0e0',        # Gris claro (con X)
            'CORONA': '#ffd700',         # Dorado
            'IMPLANTE': '#9b59b6',       # Púrpura
            'EXTRACCION': '#ff8c00',     # Naranja
            'TRATAMIENTO_CONDUCTO': '#2ecc71', # Verde
            'PROTESIS': '#34495e',       # Gris oscuro
            'SANO': 'white'
        }
        return colors.get(estado, 'white')

    def post(self, request, *args, **kwargs):
        historia = self.get_object()
        
        if 'procedimiento' in request.POST:
            SesionTratamiento.objects.create(
                historia=historia,
                procedimiento=request.POST.get('procedimiento'),
                descripcion=request.POST.get('descripcion'),
                costo=request.POST.get('costo'),
                odontologo=request.user
            )
            return redirect(reverse('historia_detail', kwargs={'pk': historia.pk}))
        
        elif 'pieza' in request.POST:
            # HTMX request to update tooth state
            pieza = request.POST.get('pieza')
            cara = request.POST.get('cara', 'G')
            estado = request.POST.get('estado')
            
            Odontograma.objects.create(
                historia=historia,
                pieza_dental=pieza,
                cara=cara,
                estado=estado
            )
            
            return JsonResponse({
                'status': 'success',
                'color': self._get_color_for_estado(estado)
            })

        elif 'anamnesis_update' in request.POST:
            anamnesis = historia.anamnesis
            anamnesis.alergias_dentales = request.POST.get('alergias_dentales')
            anamnesis.medicamentos = request.POST.get('medicamentos')
            anamnesis.antecedentes_sistemicos = request.POST.get('antecedentes_sistemicos')
            anamnesis.save()
            return redirect(reverse('historia_detail', kwargs={'pk': historia.pk}))
            
        return redirect(reverse('historia_detail', kwargs={'pk': historia.pk}))

class HistoriaRedirectView(LoginRequiredMixin, RedirectView):
    def get_redirect_url(self, *args, **kwargs):
        paciente_id = self.kwargs.get('paciente_id')
        paciente = get_object_or_404(Paciente, pk=paciente_id)
        
        # Get or create the HistoriaClinica and its Anamnesis
        historia, created = HistoriaClinica.objects.get_or_create(paciente=paciente)
        if created:
            Anamnesis.objects.create(historia=historia)
            
        return reverse('historia_detail', kwargs={'pk': historia.pk})

from apps.pacientes.services import generate_consentimiento_pdf

class ConsentimientoPDFView(LoginRequiredMixin, View):
    def get(self, request, pk, *args, **kwargs):
        paciente = get_object_or_404(Paciente, pk=pk)
        pdf_content = generate_consentimiento_pdf(paciente, request)
        
        response = HttpResponse(content_type='application/pdf')
        response['Content-Disposition'] = f'inline; filename="Consentimiento_{paciente.ci}.pdf"'
        response.write(pdf_content)
        return response
