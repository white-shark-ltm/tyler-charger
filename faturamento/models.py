from decimal import Decimal

from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class BillingPeriod(models.Model):
    '''Persisted snapshot of a 15→15 billing cycle for a store.

    Fully derived from the collectors' daily ledger; recomputed on demand
    (no manual entry). Kept so the consolidated figures have a home and can
    be audited over time.
    '''

    tenant = models.ForeignKey(
        'tenants.Tenant',
        verbose_name=_('loja'),
        on_delete=models.CASCADE,
        related_name='billing_periods',
    )
    year = models.PositiveIntegerField(_('ano'))
    start_date = models.DateField(_('início do ciclo'))
    end_date = models.DateField(_('fim do ciclo'))
    label = models.CharField(_('competência'), max_length=60)

    total_collected = models.DecimalField(
        _('total cobrado'), max_digits=14, decimal_places=2,
        default=Decimal('0.00'),
    )
    total_commission = models.DecimalField(
        _('total comissão'), max_digits=14, decimal_places=2,
        default=Decimal('0.00'),
    )
    total_advances = models.DecimalField(
        _('total vales'), max_digits=14, decimal_places=2,
        default=Decimal('0.00'),
    )
    net = models.DecimalField(
        _('líquido'), max_digits=14, decimal_places=2,
        default=Decimal('0.00'),
        help_text=_('Total cobrado menos a comissão dos cobradores.'),
    )

    recomputed_at = models.DateTimeField(_('recalculado em'),
                                         default=timezone.now)

    class Meta:
        verbose_name = _('período de faturamento')
        verbose_name_plural = _('períodos de faturamento')
        ordering = ('-start_date',)
        constraints = [
            models.UniqueConstraint(
                fields=('tenant', 'start_date'),
                name='unique_billing_period_per_tenant_start',
            ),
        ]

    def __str__(self):
        return f'{self.tenant} - {self.label}'
