from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect
from django.views.generic import FormView

from accounts.mixins import TenantViewMixin
from vendas.models import Sale

from .forms import PaymentForm
from .services import register_payment


class RegisterPaymentView(TenantViewMixin, FormView):
    '''Record a payment against a sale, then bounce to the sale detail.'''

    form_class = PaymentForm
    http_method_names = ('post',)

    def dispatch(self, request, *args, **kwargs):
        self.sale = get_object_or_404(
            self.scope(Sale.objects.all()), pk=kwargs['sale_pk']
        )
        return super().dispatch(request, *args, **kwargs)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['sale'] = self.sale
        return kwargs

    def form_valid(self, form):
        register_payment(
            sale=self.sale,
            amount=form.cleaned_data['amount'],
            method=form.cleaned_data['method'],
            installment=form.cleaned_data.get('installment'),
            paid_at=form.cleaned_data.get('paid_at'),
            notes=form.cleaned_data.get('notes', ''),
            received_by=self.request.user,
        )
        messages.success(self.request, 'Pagamento registrado com sucesso.')
        return redirect('vendas:detail', pk=self.sale.pk)

    def form_invalid(self, form):
        errors = '; '.join(
            f'{field}: {", ".join(msgs)}'
            for field, msgs in form.errors.items()
        )
        messages.error(self.request, f'Não foi possível registrar: {errors}')
        return redirect('vendas:detail', pk=self.sale.pk)
