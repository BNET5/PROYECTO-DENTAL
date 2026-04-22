from django.template.loader import render_to_string
from django.utils import timezone
def generate_paciente_pdf(paciente, request):
    """
    Servicio para generar el PDF de la ficha del paciente.
    """
    from weasyprint import HTML
    today = timezone.now()
    html_string = render_to_string('pacientes/paciente_pdf.html', {
        'paciente': paciente,
        'today': today,
    })
    
    html = HTML(string=html_string, base_url=request.build_absolute_uri())
    return html.write_pdf()

def generate_consentimiento_pdf(paciente, request):
    """
    Servicio para generar el PDF del consentimiento informado.
    """
    from weasyprint import HTML
    today = timezone.now()
    html_string = render_to_string('historias/consentimiento_pdf.html', {
        'paciente': paciente,
        'today': today,
    })
    
    html = HTML(string=html_string, base_url=request.build_absolute_uri())
    return html.write_pdf()
