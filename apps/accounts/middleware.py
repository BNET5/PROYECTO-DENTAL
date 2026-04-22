from django.utils import timezone
from apps.accounts.models import AuditoriaAcceso
from django.urls import resolve

class ClinicalAuditMiddleware:
    """
    Middleware para registrar accesos a información clínica sensible (PHIs).
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        
        # Solo registrar si el usuario está autenticado y es una vista de historia clínica
        if request.user.is_authenticated:
            try:
                current_url = resolve(request.path_info).url_name
                sensitive_urls = ['historia_detail', 'radiografia_detail', 'paciente_detail']
                
                if current_url in sensitive_urls:
                    AuditoriaAcceso.objects.create(
                        usuario=request.user,
                        accion=f"Acceso a {current_url}",
                        modelo_afectado=current_url.split('_')[0],
                        objeto_id=request.path.split('/')[-2], # Asumiendo ID al final
                        ip=self.get_client_ip(request),
                        user_agent=request.META.get('HTTP_USER_AGENT', '')
                    )
            except Exception as e:
                print(f"Error registrando auditoría: {e}")
                
        return response

    def get_client_ip(self, request):
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip
