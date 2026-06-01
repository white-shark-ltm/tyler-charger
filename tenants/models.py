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

    name = models.CharField(_('name'), max_length=150)
    slug = models.SlugField(
        _('slug'),
        max_length=160,
        unique=True,
        help_text=_('Unique identifier used in URLs and subdomains.'),
    )
    # Brazilian taxpayer registry (CNPJ); kept as a masked string.
    document = models.CharField(
        _('CNPJ'),
        max_length=18,
        blank=True,
        help_text=_('Company registration number (CNPJ).'),
    )
    email = models.EmailField(_('contact e-mail'), blank=True)
    phone = models.CharField(_('phone'), max_length=20, blank=True)

    is_active = models.BooleanField(
        _('active'),
        default=True,
        help_text=_('Inactive stores are blocked from signing in.'),
    )

    created_at = models.DateTimeField(_('created at'), default=timezone.now)
    updated_at = models.DateTimeField(_('updated at'), auto_now=True)

    class Meta:
        verbose_name = _('store')
        verbose_name_plural = _('stores')
        ordering = ('name',)

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)
