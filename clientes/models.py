from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class CustomerQuerySet(models.QuerySet):
    '''Query helpers that keep customer access scoped to a tenant.'''

    def for_tenant(self, tenant):
        return self.filter(tenant=tenant)

    def active(self):
        return self.filter(is_active=True)


class Customer(models.Model):
    '''A store customer who may buy on credit (crediario).

    Customers are owned by a single :class:`tenants.models.Tenant`; all
    sales and payments hang off the customer, so the ``tenant`` FK here is
    the isolation anchor for the whole purchase history.
    '''

    tenant = models.ForeignKey(
        'tenants.Tenant',
        verbose_name=_('loja'),
        on_delete=models.CASCADE,
        related_name='customers',
    )

    full_name = models.CharField(_('nome completo'), max_length=180)
    # Brazilian individual taxpayer registry (CPF).
    document = models.CharField(
        _('CPF'),
        max_length=14,
        blank=True,
        help_text=_('Número do CPF.'),
    )
    email = models.EmailField(_('e-mail'), blank=True)
    phone = models.CharField(_('telefone'), max_length=20, blank=True)
    birth_date = models.DateField(_('data de nascimento'), null=True,
                                  blank=True)

    # Address
    address = models.CharField(_('endereço'), max_length=200, blank=True)
    address_number = models.CharField(_('número'), max_length=20, blank=True)
    district = models.CharField(_('bairro'), max_length=120, blank=True)
    city = models.CharField(_('cidade'), max_length=120, blank=True)
    state = models.CharField(_('UF'), max_length=2, blank=True)
    zip_code = models.CharField(_('CEP'), max_length=9, blank=True)

    credit_limit = models.DecimalField(
        _('limite de crédito'),
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00'),
        help_text=_('Saldo devedor máximo permitido no crediário.'),
    )
    notes = models.TextField(_('observações'), blank=True)
    is_active = models.BooleanField(_('ativo'), default=True)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_('cadastrado por'),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_customers',
    )
    created_at = models.DateTimeField(_('criado em'), default=timezone.now)
    updated_at = models.DateTimeField(_('atualizado em'), auto_now=True)

    objects = CustomerQuerySet.as_manager()

    class Meta:
        verbose_name = _('cliente')
        verbose_name_plural = _('clientes')
        ordering = ('full_name',)
        constraints = [
            # CPF must be unique within a store, but stays optional (blank).
            models.UniqueConstraint(
                fields=('tenant', 'document'),
                condition=~models.Q(document=''),
                name='unique_customer_document_per_tenant',
            ),
        ]

    def __str__(self):
        return self.full_name
