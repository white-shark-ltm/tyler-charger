from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Sum
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class InstallmentQuerySet(models.QuerySet):
    '''Query helpers; tenant isolation rides through the parent sale.'''

    def for_tenant(self, tenant):
        return self.filter(sale__tenant=tenant)

    def open(self):
        return self.exclude(
            status__in=(Installment.Status.PAID, Installment.Status.CANCELLED)
        )

    def overdue(self, reference_date=None):
        reference_date = reference_date or timezone.localdate()
        return self.open().filter(due_date__lt=reference_date)


class Installment(models.Model):
    '''One due slot (parcela) of a financed sale's payment schedule.'''

    class Status(models.TextChoices):
        PENDING = 'pending', _('Pendente')
        PAID = 'paid', _('Paga')
        OVERDUE = 'overdue', _('Vencida')
        CANCELLED = 'cancelled', _('Cancelada')

    sale = models.ForeignKey(
        'vendas.Sale',
        verbose_name=_('venda'),
        on_delete=models.CASCADE,
        related_name='installments',
    )
    collector = models.ForeignKey(
        'cobradores.Cobrador',
        verbose_name=_('cobrador'),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='installments',
        help_text=_('Cobrador responsável por esta parcela.'),
    )
    number = models.PositiveIntegerField(_('número da parcela'))
    due_date = models.DateField(_('vencimento'))
    amount = models.DecimalField(
        _('valor'),
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00'),
    )
    status = models.CharField(
        _('situação'),
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    paid_at = models.DateTimeField(_('pago em'), null=True, blank=True)

    created_at = models.DateTimeField(_('criada em'), default=timezone.now)
    updated_at = models.DateTimeField(_('atualizada em'), auto_now=True)

    objects = InstallmentQuerySet.as_manager()

    class Meta:
        verbose_name = _('parcela')
        verbose_name_plural = _('parcelas')
        ordering = ('sale', 'number')
        constraints = [
            models.UniqueConstraint(
                fields=('sale', 'number'),
                name='unique_installment_number_per_sale',
            ),
        ]

    def __str__(self):
        return f'{self.sale} - {self.number}/{self.sale.installments_count}'

    @property
    def amount_paid(self):
        total = self.payments.aggregate(total=Sum('amount'))['total']
        return total or Decimal('0.00')

    @property
    def balance(self):
        return self.amount - self.amount_paid

    def is_overdue(self, reference_date=None):
        if self.status in (self.Status.PAID, self.Status.CANCELLED):
            return False
        reference_date = reference_date or timezone.localdate()
        return self.due_date < reference_date


class PaymentQuerySet(models.QuerySet):
    '''Query helpers; tenant isolation rides through the parent sale.'''

    def for_tenant(self, tenant):
        return self.filter(sale__tenant=tenant)


class Payment(models.Model):
    '''An actual amount of money received against a sale/installment.'''

    class Method(models.TextChoices):
        CASH = 'cash', _('Dinheiro')
        PIX = 'pix', _('Pix')
        DEBIT = 'debit', _('Cartão de débito')
        CREDIT = 'credit', _('Cartão de crédito')
        BANK_SLIP = 'bank_slip', _('Boleto')
        TRANSFER = 'transfer', _('Transferência')

    sale = models.ForeignKey(
        'vendas.Sale',
        verbose_name=_('venda'),
        on_delete=models.CASCADE,
        related_name='payments',
    )
    installment = models.ForeignKey(
        Installment,
        verbose_name=_('parcela'),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='payments',
        help_text=_('Parcela quitada por este pagamento, quando aplicável.'),
    )
    collector = models.ForeignKey(
        'cobradores.Cobrador',
        verbose_name=_('cobrador'),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='payments',
        help_text=_('Cobrador que recebeu este pagamento.'),
    )

    amount = models.DecimalField(
        _('valor'),
        max_digits=10,
        decimal_places=2,
    )
    method = models.CharField(
        _('forma'),
        max_length=20,
        choices=Method.choices,
        default=Method.CASH,
    )
    paid_at = models.DateTimeField(_('pago em'), default=timezone.now)
    notes = models.TextField(_('observações'), blank=True)

    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_('recebido por'),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='received_payments',
    )
    created_at = models.DateTimeField(_('criado em'), default=timezone.now)

    objects = PaymentQuerySet.as_manager()

    class Meta:
        verbose_name = _('pagamento')
        verbose_name_plural = _('pagamentos')
        ordering = ('-paid_at',)

    def __str__(self):
        return f'{self.sale} - {self.amount}'
