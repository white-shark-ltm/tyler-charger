from django.contrib import admin

from .models import Cobrador, CollectionCycleClose, DailyCollection, Vale


@admin.register(Cobrador)
class CobradorAdmin(admin.ModelAdmin):
    list_display = ('name', 'tenant', 'document', 'commission_rate',
                    'is_active')
    list_filter = ('tenant', 'is_active')
    search_fields = ('name', 'document', 'phone')
    autocomplete_fields = ('tenant', 'user')
    list_select_related = ('tenant',)


@admin.register(DailyCollection)
class DailyCollectionAdmin(admin.ModelAdmin):
    list_display = ('collector', 'date', 'amount_collected', 'note')
    list_filter = ('collector', 'tenant', 'date')
    search_fields = ('collector__name', 'note')
    autocomplete_fields = ('tenant', 'collector')
    date_hierarchy = 'date'
    list_select_related = ('collector',)


@admin.register(Vale)
class ValeAdmin(admin.ModelAdmin):
    list_display = ('collector', 'date', 'amount', 'description')
    list_filter = ('collector', 'tenant', 'date')
    search_fields = ('collector__name', 'description')
    autocomplete_fields = ('tenant', 'collector')
    date_hierarchy = 'date'
    list_select_related = ('collector',)


@admin.register(CollectionCycleClose)
class CollectionCycleCloseAdmin(admin.ModelAdmin):
    list_display = ('collector', 'start_date', 'end_date', 'total_collected',
                    'total_commission', 'total_advances', 'balance',
                    'closed_at')
    list_filter = ('collector', 'tenant')
    search_fields = ('collector__name',)
    autocomplete_fields = ('tenant', 'collector', 'closed_by')
    date_hierarchy = 'start_date'
    list_select_related = ('collector',)
