from django import forms

from accounts.form_mixins import TailwindFormMixin

from .models import Installment, Payment


class PaymentForm(TailwindFormMixin, forms.Form):
    '''Quick payment entry tied to a single sale.

    The installment dropdown is limited to the sale's open installments;
    leaving it blank records a loose payment against the sale.
    '''

    installment = forms.ModelChoiceField(
        queryset=Installment.objects.none(),
        required=False,
        label='Parcela',
        empty_label='— Sem parcela específica —',
    )
    amount = forms.DecimalField(
        max_digits=10,
        decimal_places=2,
        min_value=0,
        label='Valor',
    )
    method = forms.ChoiceField(
        choices=Payment.Method.choices,
        label='Forma de pagamento',
    )
    paid_at = forms.DateTimeField(
        required=False,
        label='Data/hora',
        widget=forms.DateTimeInput(attrs={'type': 'datetime-local'}),
    )
    notes = forms.CharField(required=False, label='Observações',
                            widget=forms.Textarea)

    def __init__(self, *args, sale=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.sale = sale
        if sale is not None:
            self.fields['installment'].queryset = sale.installments.open()
        self.style_fields()

    def clean_installment(self):
        installment = self.cleaned_data.get('installment')
        if installment is not None and self.sale is not None:
            if installment.sale_id != self.sale.pk:
                raise forms.ValidationError(
                    'Parcela não pertence a esta venda.'
                )
        return installment
