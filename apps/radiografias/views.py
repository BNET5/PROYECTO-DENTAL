from django.views.generic import ListView, View, DeleteView
from django.contrib.auth.mixins import LoginRequiredMixin
from .models import Radiografia, DiagnosticoIA
from apps.pacientes.models import Paciente
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from .tasks import process_radiografia_ia_task
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy

class RadiografiaListView(LoginRequiredMixin, ListView):
    model = Radiografia
    template_name = 'radiografias/radiografia_list.html'
    context_object_name = 'radiografias'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['pacientes_all'] = Paciente.objects.all()
        return context

    def post(self, request, *args, **kwargs):
        # Handle manual upload from list view
        paciente_id = request.POST.get('paciente')
        imagen = request.FILES.get('imagen')
        tipo = request.POST.get('tipo')
        pieza = request.POST.get('pieza_dental')
        
        rad = Radiografia.objects.create(
            paciente_id=paciente_id,
            imagen=imagen,
            tipo=tipo,
            pieza_dental=pieza
        )
        
        # Trigger IA automatically
        process_radiografia_ia_task.delay(rad.id)
        
        return redirect('radiografia_list')

class RadiografiaIAResultsView(LoginRequiredMixin, View):
    def get(self, request, pk, *args, **kwargs):
        rad = get_object_or_404(Radiografia, pk=pk)
        try:
            diag = rad.resultado_ia
            return JsonResponse({
                'analizada': True,
                'confianza': diag.confianza,
                'detecciones': diag.resultado_json.get('detections', []),
                'validado': diag.validado
            })
        except Radiografia.resultado_ia.RelatedObjectDoesNotExist:
            return JsonResponse({'analizada': False})

@method_decorator(csrf_exempt, name='dispatch')
class RadiografiaIAProcessView(LoginRequiredMixin, View):
    def post(self, request, pk, *args, **kwargs):
        process_radiografia_ia_task.delay(pk)
        return JsonResponse({'status': 'processing'})

class RadiografiaDeleteView(LoginRequiredMixin, DeleteView):
    model = Radiografia
    
    def get_success_url(self):
        next_url = self.request.GET.get('next')
        if next_url:
            return next_url
        return reverse_lazy('radiografia_list')

    def get(self, request, *args, **kwargs):
        # Redirect GET requests to prevent accidental deletions
        return self.post(request, *args, **kwargs)
