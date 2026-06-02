from django.contrib import admin

from .models import BillingPeriod


@admin.register(BillingPeriod)
class BillingPeriodAdmin(admin.ModelAdmin):
    list_display = ('tenant', 'label', 'year', 'total_collected',
                    'total_commission', 'total_advances', 'net',
                    'recomputed_at')
    list_filter = ('tenant', 'year')
    search_fields = ('label',)
    autocomplete_fields = ('tenant',)
    date_hierarchy = 'start_date'
    list_select_related = ('tenant',)
