from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.translation import gettext_lazy as _

from .models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    '''Admin for the custom user model, exposing the ``tenant`` link.'''

    list_display = (
        'username',
        'email',
        'tenant',
        'is_staff',
        'is_superuser',
        'is_active',
    )
    list_filter = ('tenant', 'is_staff', 'is_superuser', 'is_active', 'groups')
    search_fields = ('username', 'first_name', 'last_name', 'email')
    autocomplete_fields = ('tenant',)

    # Extend the stock fieldsets with the tenant scoping field.
    fieldsets = BaseUserAdmin.fieldsets + (
        (_('Tenant'), {'fields': ('tenant',)}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        (_('Tenant'), {'fields': ('tenant',)}),
    )
