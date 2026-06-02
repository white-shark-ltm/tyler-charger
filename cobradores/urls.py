from django.urls import path

from .views import (
    AddValeView,
    CloseCycleView,
    CobradorCreateView,
    CobradorDetailView,
    CobradorListView,
)

app_name = 'cobradores'

urlpatterns = [
    path('', CobradorListView.as_view(), name='list'),
    path('novo/', CobradorCreateView.as_view(), name='create'),
    path('<int:pk>/', CobradorDetailView.as_view(), name='detail'),
    path('<int:pk>/vale/', AddValeView.as_view(), name='add_vale'),
    path('<int:pk>/fechar/', CloseCycleView.as_view(), name='close_cycle'),
]
