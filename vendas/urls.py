from django.urls import path

from .views import SaleCreateView, SaleDetailView, SaleListView

app_name = 'vendas'

urlpatterns = [
    path('', SaleListView.as_view(), name='list'),
    path('nova/', SaleCreateView.as_view(), name='create'),
    path('<int:pk>/', SaleDetailView.as_view(), name='detail'),
]
