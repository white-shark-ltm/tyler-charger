from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models
from django.utils.translation import gettext_lazy as _


class UserQuerySet(models.QuerySet):
    '''Query helpers that make tenant isolation explicit at the ORM level.'''

    def for_tenant(self, tenant):
        '''Return only the users that belong to ``tenant``.'''
        return self.filter(tenant=tenant)

    def global_staff(self):
        '''Return platform-wide staff (users not bound to any tenant).'''
        return self.filter(tenant__isnull=True)


class CustomUserManager(UserManager):
    '''User manager wired to :class:`UserQuerySet`.

    ``create_superuser`` deliberately leaves ``tenant`` empty: superusers
    are global staff and must not be scoped to a single store.
    '''

    def get_queryset(self):
        return UserQuerySet(self.model, using=self._db)

    def for_tenant(self, tenant):
        return self.get_queryset().for_tenant(tenant)

    def global_staff(self):
        return self.get_queryset().global_staff()


class User(AbstractUser):
    '''Custom user model scoped to a :class:`tenants.models.Tenant`.

    Regular users always belong to exactly one store. The ``tenant`` FK is
    nullable on purpose so platform superusers/global staff can exist
    without being tied to a single store. Application code should always
    filter tenant-scoped data by ``request.user.tenant`` to keep stores
    isolated from one another.
    '''

    tenant = models.ForeignKey(
        'tenants.Tenant',
        verbose_name=_('loja'),
        on_delete=models.CASCADE,
        related_name='users',
        null=True,
        blank=True,
        help_text=_(
            'Loja à qual este usuário pertence. Deixe vazio apenas para '
            'superusuários/equipe global.'
        ),
    )

    objects = CustomUserManager()

    class Meta(AbstractUser.Meta):
        verbose_name = _('usuário')
        verbose_name_plural = _('usuários')

    @property
    def is_global_staff(self):
        '''True when the user is platform staff not bound to any store.'''
        return self.tenant_id is None
