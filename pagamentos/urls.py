from django.urls import path

from .views import RegisterPaymentView

app_name = 'pagamentos'

urlpatterns = [
    path(
        'venda/<int:sale_pk>/registrar/',
        RegisterPaymentView.as_view(),
        name='register',
    ),
]
