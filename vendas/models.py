from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Sum
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class SaleQuerySet(models.QuerySet):
    '''Query helpers that keep sales scoped to a tenant.'''

    def for_tenant(self, tenant):
        return self.filter(tenant=tenant)

    def open(self):
        return self.filter(status=Sale.Status.OPEN)


class Sale(models.Model):
    '''A sale, either paid up front or financed as an installment plan.

    Links the buying :class:`clientes.models.Customer` to its payment
    schedule. When ``payment_method`` is ``INSTALLMENT`` the sale owns a set
    of :class:`pagamentos.models.Installment` rows; the actual money received
    is tracked by :class:`pagamentos.models.Payment`.
    '''

    class PaymentMethod(models.TextChoices):
        CASH = 'cash', _('À vista')
        INSTALLMENT = 'installment', _('Crediário')

    class Status(models.TextChoices):
        OPEN = 'open', _('Em aberto')
        PAID = 'paid', _('Paga')
        CANCELLED = 'cancelled', _('Cancelada')

    tenant = models.ForeignKey(
        'tenants.Tenant',
        verbose_name=_('loja'),
        on_delete=models.CASCADE,
        related_name='sales',
    )
    customer = models.ForeignKey(
        'clientes.Customer',
        verbose_name=_('cliente'),
        on_delete=models.PROTECT,
        related_name='sales',
    )
    collector = models.ForeignKey(
        'cobradores.Cobrador',
        verbose_name=_('cobrador responsável'),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sales',
        help_text=_('Cobrador responsável por cobrar esta venda.'),
    )

    code = models.CharField(
        _('código'),
        max_length=30,
        blank=True,
        help_text=_('Código/número do recibo da venda (opcional).'),
    )
    payment_method = models.CharField(
        _('forma de pagamento'),
        max_length=20,
        choices=PaymentMethod.choices,
        default=PaymentMethod.CASH,
    )
    status = models.CharField(
        _('situação'),
        max_length=20,
        choices=Status.choices,
        default=Status.OPEN,
    )

    total_amount = models.DecimalField(
        _('valor total'),
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00'),
    )
    down_payment = models.DecimalField(
        _('entrada'),
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00'),
        help_text=_('Valor pago no momento da venda (entrada).'),
    )
    installments_count = models.PositiveIntegerField(
        _('número de parcelas'),
        default=1,
    )
    first_due_date = models.DateField(
        _('primeiro vencimento'),
        null=True,
        blank=True,
    )

    notes = models.TextField(_('observações'), blank=True)
    sold_at = models.DateTimeField(_('vendido em'), default=timezone.now)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_('vendido por'),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sales',
    )
    created_at = models.DateTimeField(_('criada em'), default=timezone.now)
    updated_at = models.DateTimeField(_('atualizada em'), auto_now=True)

    objects = SaleQuerySet.as_manager()

    class Meta:
        verbose_name = _('venda')
        verbose_name_plural = _('vendas')
        ordering = ('-sold_at',)
        constraints = [
            models.UniqueConstraint(
                fields=('tenant', 'code'),
                condition=~models.Q(code=''),
                name='unique_sale_code_per_tenant',
            ),
        ]

    def __str__(self):
        label = self.code or f'#{self.pk}'
        return f'{label} - {self.customer}'

    @property
    def financed_amount(self):
        '''Total minus the down payment: what is owed on credit.'''
        return self.total_amount - self.down_payment

    @property
    def amount_paid(self):
        '''Sum of every payment received against this sale.'''
        total = self.payments.aggregate(total=Sum('amount'))['total']
        return total or Decimal('0.00')

    @property
    def balance(self):
        '''Outstanding balance still owed by the customer.'''
        return self.total_amount - self.amount_paid

    def recalculate_total(self, save=True):
        '''Refresh ``total_amount`` from the related sale items.'''
        total = self.items.aggregate(total=Sum('line_total'))['total']
        self.total_amount = total or Decimal('0.00')
        if save:
            self.save(update_fields=('total_amount', 'updated_at'))
        return self.total_amount


class SaleItem(models.Model):
    '''A single line on a sale.

    Kept description-based so sales can be recorded before a product
    catalogue app exists; ``line_total`` is denormalized for fast totals.
    '''

    sale = models.ForeignKey(
        Sale,
        verbose_name=_('venda'),
        on_delete=models.CASCADE,
        related_name='items',
    )
    description = models.CharField(_('descrição'), max_length=200)
    quantity = models.DecimalField(
        _('quantidade'),
        max_digits=10,
        decimal_places=3,
        default=Decimal('1'),
    )
    unit_price = models.DecimalField(
        _('preço unitário'),
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00'),
    )
    line_total = models.DecimalField(
        _('total do item'),
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00'),
        editable=False,
    )

    class Meta:
        verbose_name = _('item da venda')
        verbose_name_plural = _('itens da venda')

    def __str__(self):
        return f'{self.description} ({self.quantity} x {self.unit_price})'

    def save(self, *args, **kwargs):
        self.line_total = (self.quantity or Decimal('0')) * (
            self.unit_price or Decimal('0')
        )
        super().save(*args, **kwargs)
