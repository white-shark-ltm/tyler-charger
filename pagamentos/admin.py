from django.contrib import admin

from .models import Installment, Payment


class PaymentInline(admin.TabularInline):
    model = Payment
    extra = 0
    fields = ('amount', 'method', 'paid_at', 'received_by')
    autocomplete_fields = ('received_by',)


@admin.register(Installment)
class InstallmentAdmin(admin.ModelAdmin):
    list_display = (
        'sale',
        'number',
        'collector',
        'due_date',
        'amount',
        'status',
        'paid_at',
    )
    list_filter = ('status', 'collector', 'due_date', 'sale__tenant')
    search_fields = (
        'sale__code',
        'sale__customer__full_name',
        'sale__customer__document',
    )
    autocomplete_fields = ('sale', 'collector')
    readonly_fields = ('created_at', 'updated_at')
    list_select_related = ('sale', 'sale__customer', 'collector')
    date_hierarchy = 'due_date'
    inlines = (PaymentInline,)


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = (
        'sale',
        'installment',
        'collector',
        'amount',
        'method',
        'paid_at',
        'received_by',
    )
    list_filter = ('method', 'collector', 'paid_at', 'sale__tenant')
    search_fields = (
        'sale__code',
        'sale__customer__full_name',
        'sale__customer__document',
    )
    autocomplete_fields = ('sale', 'installment', 'collector', 'received_by')
    readonly_fields = ('created_at',)
    list_select_related = ('sale', 'installment', 'collector', 'received_by')
    date_hierarchy = 'paid_at'
