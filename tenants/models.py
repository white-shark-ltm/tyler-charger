from django.db import models
from django.utils import timezone
from django.utils.text import slugify
from django.utils.translation import gettext_lazy as _


class Tenant(models.Model):
    '''Represents a client store (tenant) on the platform.

    Every tenant-scoped record across the platform points back to a
    ``Tenant`` instance, which is the anchor for data isolation between
    stores. See :class:`accounts.models.User` for the user-side link.
    '''

    name = models.CharField(_('nome'), max_length=150)
    slug = models.SlugField(
        _('identificador'),
        max_length=160,
        unique=True,
        help_text=_('Identificador único usado em URLs e subdomínios.'),
    )
    # Brazilian taxpayer registry (CNPJ); kept as a masked string.
    document = models.CharField(
        _('CNPJ'),
        max_length=18,
        blank=True,
        help_text=_('Número de inscrição da empresa (CNPJ).'),
    )
    email = models.EmailField(_('e-mail de contato'), blank=True)
    phone = models.CharField(_('telefone'), max_length=20, blank=True)

    is_active = models.BooleanField(
        _('ativa'),
        default=True,
        help_text=_('Lojas inativas ficam bloqueadas para acesso.'),
    )

    created_at = models.DateTimeField(_('criada em'), default=timezone.now)
    updated_at = models.DateTimeField(_('atualizada em'), auto_now=True)

    class Meta:
        verbose_name = _('loja')
        verbose_name_plural = _('lojas')
        ordering = ('name',)

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)
