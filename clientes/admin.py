from django.contrib import admin

from .models import Customer


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = (
        'full_name',
        'document',
        'tenant',
        'phone',
        'credit_limit',
        'is_active',
    )
    list_filter = ('tenant', 'is_active', 'city', 'state')
    search_fields = ('full_name', 'document', 'email', 'phone')
    autocomplete_fields = ('tenant',)
    readonly_fields = ('created_at', 'updated_at')
    list_select_related = ('tenant',)
