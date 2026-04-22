from django.views.generic import ListView, DetailView, CreateView, UpdateView
from django.contrib.auth.mixins import LoginRequiredMixin
from .models import Cita
from apps.pacientes.models import Paciente
from apps.accounts.models import CustomUser
from django.urls import reverse_lazy
from django.http import JsonResponse
from django.utils import timezone
from django.shortcuts import redirect

class CitaListView(LoginRequiredMixin, ListView):
    model = Cita
    template_name = 'citas/cita_list.html'
    context_object_name = 'citas'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['pacientes'] = Paciente.objects.all()
        context['odontologos'] = CustomUser.objects.filter(role='ODONTOLOGO')
        return context
    
    def post(self, request, *args, **kwargs):
        paciente_id = request.POST.get('paciente')
        odontologo_id = request.POST.get('odontologo')
        fecha_hora = request.POST.get('fecha_hora')
        tipo = request.POST.get('tipo')
        
        Cita.objects.create(
            paciente_id=paciente_id,
            odontologo_id=odontologo_id,
            fecha_hora=fecha_hora,
            tipo=tipo
        )
        return redirect('cita_list')

class CitaDetailView(LoginRequiredMixin, DetailView):
    model = Cita
    template_name = 'citas/cita_detail.html'

class CitaUpdateView(LoginRequiredMixin, UpdateView):
    model = Cita
    template_name = 'citas/cita_form.html'
    fields = ['estado', 'notas']
    success_url = reverse_lazy('cita_list')

class CitaEventsView(LoginRequiredMixin, ListView):
    model = Cita
    
    def get(self, request, *args, **kwargs):
        start = request.GET.get('start')
        end = request.GET.get('end')
        
        citas = Cita.objects.filter(fecha_hora__range=[start, end])
        events = []
        for cita in citas:
            events.append({
                'id': cita.id,
                'title': f"{cita.paciente} - {cita.tipo}",
                'start': cita.fecha_hora.isoformat(),
                'end': (cita.fecha_hora + timezone.timedelta(hours=1)).isoformat(),
                'backgroundColor': '#0066CC' if cita.estado == 'PRO' else '#28a745',
                'url': str(reverse_lazy('cita_detail', kwargs={'pk': cita.id}))
            })
        return JsonResponse(events, safe=False)
