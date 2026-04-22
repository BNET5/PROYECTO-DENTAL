from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from apps.reportes.views import DashboardView

from apps.accounts.views import RatelimitedLoginView

urlpatterns = [
    path('', DashboardView.as_view(), name='dashboard'),
    path('admin/', admin.site.urls),
    path('accounts/login/', RatelimitedLoginView.as_view(), name='account_login'), # Overriding login
    path('accounts/', include('allauth.urls')),
    path('api/v1/accounts/', include('apps.accounts.urls')),
    path('pacientes/', include('apps.pacientes.urls')),
    path('historias/', include('apps.historias.urls')),
    path('citas/', include('apps.citas.urls')),
    path('radiografias/', include('apps.radiografias.urls')),
    path('reportes/', include('apps.reportes.urls')),
    path('notificaciones/', include('apps.notificaciones.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)

handler404 = 'sistemaodonto.views.error_404'
handler500 = 'sistemaodonto.views.error_500'
handler403 = 'sistemaodonto.views.error_403'
