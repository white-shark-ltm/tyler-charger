from django.urls import path

from .views import FaturamentoView

app_name = 'faturamento'

urlpatterns = [
    path('', FaturamentoView.as_view(), name='report'),
]
