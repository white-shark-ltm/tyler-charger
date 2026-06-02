from django.contrib import admin

from .models import Sale, SaleItem


class SaleItemInline(admin.TabularInline):
    model = SaleItem
    extra = 1
    fields = ('description', 'quantity', 'unit_price', 'line_total')
    readonly_fields = ('line_total',)


@admin.register(Sale)
class SaleAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'code',
        'customer',
        'collector',
        'tenant',
        'payment_method',
        'status',
        'total_amount',
        'sold_at',
    )
    list_filter = ('tenant', 'collector', 'status', 'payment_method',
                   'sold_at')
    search_fields = ('code', 'customer__full_name', 'customer__document')
    autocomplete_fields = ('tenant', 'customer', 'collector', 'created_by')
    readonly_fields = ('created_at', 'updated_at')
    list_select_related = ('tenant', 'customer', 'collector')
    date_hierarchy = 'sold_at'
    inlines = (SaleItemInline,)
