from django.contrib import messages
from django.urls import reverse_lazy
from django.views.generic import CreateView, DetailView, ListView

from accounts.mixins import TenantViewMixin
from pagamentos.forms import PaymentForm

from .forms import SaleForm
from .models import Sale
from .services import generate_installment_plan


class SaleListView(TenantViewMixin, ListView):
    model = Sale
    template_name = 'vendas/sale_list.html'
    context_object_name = 'sales'
    paginate_by = 20

    def get_queryset(self):
        return self.scope(Sale.objects.all()).select_related('customer')


class SaleCreateView(TenantViewMixin, CreateView):
    model = Sale
    form_class = SaleForm
    template_name = 'vendas/sale_form.html'

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.request.user
        return kwargs

    def form_valid(self, form):
        response = super().form_valid(form)
        if self.object.payment_method == Sale.PaymentMethod.INSTALLMENT:
            generate_installment_plan(self.object)
            messages.success(
                self.request,
                'Venda registrada e parcelas geradas com sucesso.',
            )
        else:
            messages.success(self.request, 'Venda registrada com sucesso.')
        return response

    def get_success_url(self):
        return reverse_lazy('vendas:detail', kwargs={'pk': self.object.pk})


class SaleDetailView(TenantViewMixin, DetailView):
    model = Sale
    template_name = 'vendas/sale_detail.html'
    context_object_name = 'sale'

    def get_queryset(self):
        return self.scope(Sale.objects.all()).select_related(
            'customer', 'tenant', 'created_by'
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['items'] = self.object.items.all()
        context['installments'] = self.object.installments.all()
        context['payments'] = self.object.payments.select_related(
            'installment', 'received_by'
        )
        context['payment_form'] = PaymentForm(sale=self.object)
        return context
