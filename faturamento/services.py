'''Billing consolidation services.

Everything here is derived from the collectors' daily ledger
(:class:`cobradores.models.DailyCollection`) and advances
(:class:`cobradores.models.Vale`); there is no manual data entry. Figures
are aggregated per 15→15 cycle, matching how the owner closes the books.
'''

from datetime import date
from decimal import Decimal

from django.db.models import Sum
from django.utils import timezone

from cobradores.models import DailyCollection, Vale
from cobradores.services import cycle_bounds

from .models import BillingPeriod

MONTH_NAMES = (
    'Janeiro', 'Fevereiro', 'Março', 'Abril', 'Maio', 'Junho',
    'Julho', 'Agosto', 'Setembro', 'Outubro', 'Novembro', 'Dezembro',
)


def _scoped(queryset, tenant):
    '''Filter by tenant, or leave global for platform staff (tenant=None).'''
    return queryset.filter(tenant=tenant) if tenant is not None else queryset


def period_label(start, end):
    '''Human label like "Abril 15/04 a 14/05".'''
    return (
        f'{MONTH_NAMES[start.month - 1]} '
        f'{start:%d/%m} a {end:%d/%m}'
    )


def compute_period(tenant, start, end):
    '''Aggregate collected/commission/advances for one cycle.

    Commission honours each collector's own rate by grouping the collected
    amounts by rate before applying it.
    '''
    dailies = _scoped(
        DailyCollection.objects.filter(date__range=(start, end)), tenant
    )
    collected = dailies.aggregate(
        total=Sum('amount_collected')
    )['total'] or Decimal('0.00')

    commission = Decimal('0.00')
    grouped = dailies.values('collector__commission_rate').annotate(
        sub=Sum('amount_collected')
    )
    for group in grouped:
        rate = group['collector__commission_rate'] or Decimal('0')
        sub = group['sub'] or Decimal('0.00')
        commission += (sub * rate / Decimal('100'))
    commission = commission.quantize(Decimal('0.01'))

    advances = _scoped(
        Vale.objects.filter(date__range=(start, end)), tenant
    ).aggregate(total=Sum('amount'))['total'] or Decimal('0.00')

    return {
        'start': start,
        'end': end,
        'label': period_label(start, end),
        'total_collected': collected,
        'total_commission': commission,
        'total_advances': advances,
        'net': collected - commission,
    }


def available_years(tenant):
    '''Distinct years present in the ledger (for the year selector).'''
    years = _scoped(DailyCollection.objects.all(), tenant).dates(
        'date', 'year', order='DESC'
    )
    return [d.year for d in years]


def year_report(tenant, year):
    '''Consolidated month-by-month report for a year's 15→15 cycles.

    Each "month" cycle starts on the 15th of that month. When ``tenant`` is
    set, the computed periods are also persisted as :class:`BillingPeriod`
    snapshots; for platform staff (tenant=None) the report is computed
    live without persisting.
    '''
    periods = []
    totals = {
        'total_collected': Decimal('0.00'),
        'total_commission': Decimal('0.00'),
        'total_advances': Decimal('0.00'),
        'net': Decimal('0.00'),
    }
    for month in range(1, 13):
        start, end = cycle_bounds(date(year, month, 15))
        data = compute_period(tenant, start, end)
        periods.append(data)
        for key in totals:
            totals[key] += data[key]

        if tenant is not None:
            BillingPeriod.objects.update_or_create(
                tenant=tenant,
                start_date=start,
                defaults={
                    'year': year,
                    'end_date': end,
                    'label': data['label'],
                    'total_collected': data['total_collected'],
                    'total_commission': data['total_commission'],
                    'total_advances': data['total_advances'],
                    'net': data['net'],
                    'recomputed_at': timezone.now(),
                },
            )

    return {'year': year, 'periods': periods, 'totals': totals}
