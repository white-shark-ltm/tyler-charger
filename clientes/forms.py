from django import forms

from accounts.form_mixins import TailwindFormMixin
from tenants.models import Tenant

from .models import Customer


class CustomerForm(TailwindFormMixin, forms.ModelForm):
    '''Create/edit a customer, scoping the tenant to the logged-in user.

    Tenant-bound users never see the ``tenant`` field (it is forced to
    their own store); global staff get to pick the store.
    '''

    class Meta:
        model = Customer
        fields = (
            'tenant',
            'full_name',
            'document',
            'email',
            'phone',
            'birth_date',
            'address',
            'address_number',
            'district',
            'city',
            'state',
            'zip_code',
            'credit_limit',
            'notes',
            'is_active',
        )
        widgets = {
            'birth_date': forms.DateInput(attrs={'type': 'date'}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        if user is not None and user.tenant_id is not None:
            self.fields.pop('tenant')
        else:
            self.fields['tenant'].queryset = Tenant.objects.filter(
                is_active=True
            )
        self.style_fields()

    def save(self, commit=True):
        customer = super().save(commit=False)
        if self.user is not None and self.user.tenant_id is not None:
            customer.tenant = self.user.tenant
        if customer.created_by_id is None and self.user is not None:
            customer.created_by = self.user
        if commit:
            customer.save()
        return customer
