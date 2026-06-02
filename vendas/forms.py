from django import forms

from accounts.form_mixins import TailwindFormMixin
from clientes.models import Customer
from cobradores.models import Cobrador
from tenants.models import Tenant

from .models import Sale


class SaleForm(TailwindFormMixin, forms.ModelForm):
    '''Register a sale, scoped to the logged-in user's store.

    The customer choices are limited to the active store, and the tenant
    is forced for tenant-bound users (selectable for global staff).
    '''

    class Meta:
        model = Sale
        fields = (
            'tenant',
            'customer',
            'collector',
            'code',
            'payment_method',
            'total_amount',
            'down_payment',
            'installments_count',
            'first_due_date',
            'notes',
        )
        widgets = {
            'first_due_date': forms.DateInput(attrs={'type': 'date'}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        tenant = getattr(user, 'tenant', None)

        if user is not None and tenant is not None:
            self.fields.pop('tenant')
            self.fields['customer'].queryset = Customer.objects.for_tenant(
                tenant
            ).active()
            self.fields['collector'].queryset = Cobrador.objects.for_tenant(
                tenant
            ).active()
        else:
            self.fields['tenant'].queryset = Tenant.objects.filter(
                is_active=True
            )
            self.fields['customer'].queryset = Customer.objects.active()
            self.fields['collector'].queryset = Cobrador.objects.active()

        self.style_fields()

    def clean(self):
        cleaned = super().clean()
        method = cleaned.get('payment_method')
        count = cleaned.get('installments_count') or 0
        if method == Sale.PaymentMethod.INSTALLMENT and count < 1:
            self.add_error(
                'installments_count',
                'Credit sales need at least one installment.',
            )
        # A credit sale must have a collector responsible for it.
        if method == Sale.PaymentMethod.INSTALLMENT and not cleaned.get(
            'collector'
        ):
            self.add_error(
                'collector',
                'Vendas no crediário exigem um cobrador responsável.',
            )
        down = cleaned.get('down_payment') or 0
        total = cleaned.get('total_amount') or 0
        if down > total:
            self.add_error(
                'down_payment',
                'Down payment cannot exceed the total amount.',
            )
        return cleaned

    def save(self, commit=True):
        sale = super().save(commit=False)
        if self.user is not None and self.user.tenant_id is not None:
            sale.tenant = self.user.tenant
        if sale.created_by_id is None and self.user is not None:
            sale.created_by = self.user
        if commit:
            sale.save()
        return sale
