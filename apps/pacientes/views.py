from django.views.generic import ListView, DetailView, CreateView, UpdateView, View, DeleteView
from django.contrib.auth.mixins import LoginRequiredMixin
from .models import Paciente
from django.urls import reverse_lazy
from django.template.loader import render_to_string
from django.http import HttpResponse
from django.utils import timezone
import tempfile
from django.db import models

from django import forms

class PacienteForm(forms.ModelForm):
    class Meta:
        model = Paciente
        fields = ['ci', 'nombre', 'apellido', 'fecha_nacimiento', 'sexo', 'apoderado', 'telefono', 'email', 'direccion', 'alergias', 'antecedentes_medicos', 'foto']
        widgets = {
            'ci': forms.TextInput(attrs={'class': 'form-control', 'required': 'true'}),
            'nombre': forms.TextInput(attrs={'class': 'form-control', 'required': 'true'}),
            'apellido': forms.TextInput(attrs={'class': 'form-control', 'required': 'true'}),
            'fecha_nacimiento': forms.DateInput(attrs={'class': 'form-control', 'type': 'date', 'required': 'true'}),
            'sexo': forms.Select(attrs={'class': 'form-select', 'required': 'true'}),
            'apoderado': forms.TextInput(attrs={'class': 'form-control'}),
            'telefono': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'direccion': forms.Textarea(attrs={'class': 'form-control', 'rows': '2'}),
            'alergias': forms.Textarea(attrs={'class': 'form-control', 'rows': '2'}),
            'antecedentes_medicos': forms.Textarea(attrs={'class': 'form-control', 'rows': '2'}),
            'foto': forms.FileInput(attrs={'class': 'form-control'}),
        }

class PacienteListView(LoginRequiredMixin, ListView):
    model = Paciente
    template_name = 'pacientes/paciente_list.html'
    context_object_name = 'pacientes'
    paginate_by = 10

    def get_queryset(self):
        query = self.request.GET.get('q')
        if query:
            return Paciente.objects.filter(
                models.Q(nombre__icontains=query) | 
                models.Q(apellido__icontains=query) | 
                models.Q(ci__icontains=query)
            )
        return Paciente.objects.all()

class PacienteDetailView(LoginRequiredMixin, DetailView):
    model = Paciente
    template_name = 'pacientes/paciente_detail.html'

class PacienteCreateView(LoginRequiredMixin, CreateView):
    model = Paciente
    form_class = PacienteForm
    template_name = 'pacientes/paciente_form.html'
    success_url = reverse_lazy('paciente_list')

class PacienteUpdateView(LoginRequiredMixin, UpdateView):
    model = Paciente
    form_class = PacienteForm
    template_name = 'pacientes/paciente_form.html'
    success_url = reverse_lazy('paciente_list')

class PacienteDeleteView(LoginRequiredMixin, DeleteView):
    model = Paciente
    success_url = reverse_lazy('paciente_list')

    def get(self, request, *args, **kwargs):
        # Redirect GET requests to post to handle deletion with a simple link if needed, 
        # though it's better to use a form for CSRF protection.
        return self.post(request, *args, **kwargs)

from .services import generate_paciente_pdf

class PacientePDFView(LoginRequiredMixin, View):
    def get(self, request, *args, **kwargs):
        paciente = Paciente.objects.get(pk=self.kwargs.get('pk'))
        pdf_content = generate_paciente_pdf(paciente, request)
        
        response = HttpResponse(content_type='application/pdf')
        response['Content-Disposition'] = f'inline; filename="Ficha_{paciente.ci}.pdf"'
        response.write(pdf_content)
        return response
