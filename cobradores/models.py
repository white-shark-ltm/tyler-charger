from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Sum
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class CobradorQuerySet(models.QuerySet):
    '''Query helpers that keep collectors scoped to a tenant.'''

    def for_tenant(self, tenant):
        return self.filter(tenant=tenant)

    def active(self):
        return self.filter(is_active=True)


class Cobrador(models.Model):
    '''A collector (cobrador) responsible for collecting installments.

    Each sale points to the collector responsible for it; that attribution
    flows down to the sale's installments and payments. A collector may be
    linked to a :class:`accounts.models.User` so they can log in and see
    their own collections in the future.
    '''

    tenant = models.ForeignKey(
        'tenants.Tenant',
        verbose_name=_('loja'),
        on_delete=models.CASCADE,
        related_name='collectors',
    )
    name = models.CharField(_('nome'), max_length=150)
    document = models.CharField(
        _('CPF'),
        max_length=14,
        blank=True,
        help_text=_('Número do CPF.'),
    )
    phone = models.CharField(_('telefone'), max_length=20, blank=True)
    commission_rate = models.DecimalField(
        _('comissão (%)'),
        max_digits=5,
        decimal_places=2,
        default=Decimal('8.00'),
        help_text=_('Percentual de comissão sobre o valor cobrado.'),
    )
    is_active = models.BooleanField(_('ativo'), default=True)

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        verbose_name=_('usuário de acesso'),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='collector_profile',
        help_text=_('Conta usada pelo cobrador para acessar o sistema.'),
    )

    created_at = models.DateTimeField(_('criado em'), default=timezone.now)
    updated_at = models.DateTimeField(_('atualizado em'), auto_now=True)

    objects = CobradorQuerySet.as_manager()

    class Meta:
        verbose_name = _('cobrador')
        verbose_name_plural = _('cobradores')
        ordering = ('name',)

    def __str__(self):
        return self.name

    def commission_for(self, amount):
        '''Commission earned on ``amount`` at this collector's rate.'''
        amount = amount or Decimal('0.00')
        return (amount * self.commission_rate / Decimal('100')).quantize(
            Decimal('0.01')
        )


class DailyCollection(models.Model):
    '''One day's collected amount for a collector (the diário row).

    ``amount_collected`` is recomputed from the payments the collector
    received that day (current operation) or filled by the spreadsheet
    importer (history). Commission and balance derive from it.
    '''

    tenant = models.ForeignKey(
        'tenants.Tenant',
        verbose_name=_('loja'),
        on_delete=models.CASCADE,
        related_name='daily_collections',
    )
    collector = models.ForeignKey(
        Cobrador,
        verbose_name=_('cobrador'),
        on_delete=models.CASCADE,
        related_name='daily_collections',
    )
    date = models.DateField(_('data'))
    note = models.CharField(_('anotação'), max_length=200, blank=True)
    amount_collected = models.DecimalField(
        _('total cobrado'),
        max_digits=12,
        decimal_places=2,
        default=Decimal('0.00'),
    )

    created_at = models.DateTimeField(_('criado em'), default=timezone.now)
    updated_at = models.DateTimeField(_('atualizado em'), auto_now=True)

    class Meta:
        verbose_name = _('cobrança diária')
        verbose_name_plural = _('cobranças diárias')
        ordering = ('-date',)
        constraints = [
            models.UniqueConstraint(
                fields=('collector', 'date'),
                name='unique_daily_collection_per_collector_date',
            ),
        ]

    def __str__(self):
        return f'{self.collector} - {self.date}'

    @property
    def commission(self):
        return self.collector.commission_for(self.amount_collected)

    @property
    def advances(self):
        total = self.collector.advances.filter(date=self.date).aggregate(
            total=Sum('amount')
        )['total']
        return total or Decimal('0.00')

    @property
    def balance(self):
        return self.commission - self.advances


class Vale(models.Model):
    '''An advance (vale/adiantamento) given to a collector.

    Advances are deducted from the collector's commission when settling
    the collection cycle (balance = commission - advances).
    '''

    tenant = models.ForeignKey(
        'tenants.Tenant',
        verbose_name=_('loja'),
        on_delete=models.CASCADE,
        related_name='advances',
    )
    collector = models.ForeignKey(
        Cobrador,
        verbose_name=_('cobrador'),
        on_delete=models.CASCADE,
        related_name='advances',
    )
    date = models.DateField(_('data'))
    description = models.CharField(_('descrição'), max_length=200, blank=True)
    amount = models.DecimalField(
        _('valor'),
        max_digits=12,
        decimal_places=2,
    )

    created_at = models.DateTimeField(_('criado em'), default=timezone.now)

    class Meta:
        verbose_name = _('vale')
        verbose_name_plural = _('vales')
        ordering = ('-date',)

    def __str__(self):
        return f'{self.collector} - {self.date} - {self.amount}'


class CollectionCycleClose(models.Model):
    '''Snapshot of a collector's 15→15 cycle when it is settled.

    Freezes the totals so the collector's payout history is preserved even
    if later data changes.
    '''

    tenant = models.ForeignKey(
        'tenants.Tenant',
        verbose_name=_('loja'),
        on_delete=models.CASCADE,
        related_name='cycle_closes',
    )
    collector = models.ForeignKey(
        Cobrador,
        verbose_name=_('cobrador'),
        on_delete=models.CASCADE,
        related_name='cycle_closes',
    )
    start_date = models.DateField(_('início do ciclo'))
    end_date = models.DateField(_('fim do ciclo'))

    total_collected = models.DecimalField(
        _('total cobrado'), max_digits=12, decimal_places=2,
        default=Decimal('0.00'),
    )
    total_commission = models.DecimalField(
        _('total comissão'), max_digits=12, decimal_places=2,
        default=Decimal('0.00'),
    )
    total_advances = models.DecimalField(
        _('total vales'), max_digits=12, decimal_places=2,
        default=Decimal('0.00'),
    )
    balance = models.DecimalField(
        _('saldo a pagar'), max_digits=12, decimal_places=2,
        default=Decimal('0.00'),
    )

    closed_at = models.DateTimeField(_('fechado em'), default=timezone.now)
    closed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_('fechado por'),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='closed_cycles',
    )

    class Meta:
        verbose_name = _('fechamento de ciclo')
        verbose_name_plural = _('fechamentos de ciclo')
        ordering = ('-start_date',)
        constraints = [
            models.UniqueConstraint(
                fields=('collector', 'start_date'),
                name='unique_cycle_close_per_collector_start',
            ),
        ]

    def __str__(self):
        return f'{self.collector} - {self.start_date} a {self.end_date}'
