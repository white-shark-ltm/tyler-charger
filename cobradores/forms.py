from django import forms

from accounts.form_mixins import TailwindFormMixin
from tenants.models import Tenant

from .models import Cobrador, Vale


class CobradorForm(TailwindFormMixin, forms.ModelForm):
    '''Create/edit a collector, scoping the tenant to the logged-in user.'''

    class Meta:
        model = Cobrador
        fields = (
            'tenant',
            'name',
            'document',
            'phone',
            'commission_rate',
            'is_active',
        )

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
        collector = super().save(commit=False)
        if self.user is not None and self.user.tenant_id is not None:
            collector.tenant = self.user.tenant
        if commit:
            collector.save()
        return collector


class ValeForm(TailwindFormMixin, forms.ModelForm):
    '''Register an advance (vale) for a collector within a cycle.'''

    class Meta:
        model = Vale
        fields = ('date', 'description', 'amount')
        widgets = {
            'date': forms.DateInput(attrs={'type': 'date'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.style_fields()
