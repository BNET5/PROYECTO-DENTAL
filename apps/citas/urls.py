from django.urls import path
from .views import CitaListView, CitaDetailView, CitaEventsView

urlpatterns = [
    path('', CitaListView.as_view(), name='cita_list'),
    path('events/', CitaEventsView.as_view(), name='cita_events'),
    path('<int:pk>/', CitaDetailView.as_view(), name='cita_detail'),
]
