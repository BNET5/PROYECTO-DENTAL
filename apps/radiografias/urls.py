from django.urls import path
from .views import RadiografiaListView, RadiografiaIAResultsView, RadiografiaIAProcessView, RadiografiaDeleteView

urlpatterns = [
    path('', RadiografiaListView.as_view(), name='radiografia_list'),
    path('<int:pk>/ia-results/', RadiografiaIAResultsView.as_view(), name='radiografia_ia_results'),
    path('<int:pk>/process-ia/', RadiografiaIAProcessView.as_view(), name='radiografia_ia_process'),
    path('<int:pk>/eliminar/', RadiografiaDeleteView.as_view(), name='radiografia_delete'),
]
