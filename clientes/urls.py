from django.urls import path

from .views import CustomerCreateView, CustomerListView

app_name = 'clientes'

urlpatterns = [
    path('', CustomerListView.as_view(), name='list'),
    path('novo/', CustomerCreateView.as_view(), name='create'),
]
