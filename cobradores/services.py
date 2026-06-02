'''Business services for collectors (cobradores).

The collection cycle runs from the 15th of a month to the 14th of the next
(the store closes its books on the 15th). Daily collected amounts are kept
in :class:`DailyCollection`; commission and balance are derived from them.
'''

from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from .models import CollectionCycleClose, DailyCollection, Vale

CENTS = Decimal('0.01')


def _cycle_start_for(reference):
    '''First day (the 15th) of the cycle containing ``reference``.'''
    if reference.day >= 15:
        return date(reference.year, reference.month, 15)
    year = reference.year if reference.month > 1 else reference.year - 1
    month = reference.month - 1 or 12
    return date(year, month, 15)


def cycle_bounds(reference=None):
    '''Return ``(start, end)`` of the 15→15 cycle containing ``reference``.

    ``start`` is the 15th; ``end`` is the 14th of the following month.
    '''
    reference = reference or timezone.localdate()
    start = _cycle_start_for(reference)
    next_year = start.year + (1 if start.month == 12 else 0)
    next_month = 1 if start.month == 12 else start.month + 1
    end = date(next_year, next_month, 15) - timedelta(days=1)
    return start, end


def shift_cycle(start, months):
    '''Return the bounds of the cycle ``months`` away from ``start``.'''
    index = start.month - 1 + months
    year = start.year + index // 12
    month = index % 12 + 1
    return cycle_bounds(date(year, month, 15))


def recompute_daily(collector, day):
    '''Refresh the collector's collected total for ``day`` from payments.'''
    # Imported lazily to keep the dependency direction one-way at import time.
    from pagamentos.models import Payment

    total = Payment.objects.filter(
        collector=collector, paid_at__date=day
    ).aggregate(total=Sum('amount'))['total'] or Decimal('0.00')

    DailyCollection.objects.update_or_create(
        collector=collector,
        date=day,
        defaults={
            'tenant_id': collector.tenant_id,
            'amount_collected': total,
        },
    )


def cycle_report(collector, reference=None):
    '''Build the daily report (diário) for a collector's cycle.

    Returns a dict with the cycle bounds, one row per day that has a
    collection or an advance, and the period totals.
    '''
    start, end = cycle_bounds(reference)
    rate = collector.commission_rate

    dailies = {
        dc.date: dc
        for dc in DailyCollection.objects.filter(
            collector=collector, date__range=(start, end)
        )
    }
    advances_by_date = defaultdict(list)
    for vale in Vale.objects.filter(
        collector=collector, date__range=(start, end)
    ):
        advances_by_date[vale.date].append(vale)

    rows = []
    total_collected = Decimal('0.00')
    total_advances = Decimal('0.00')
    for day in sorted(set(dailies) | set(advances_by_date)):
        collected = (
            dailies[day].amount_collected if day in dailies
            else Decimal('0.00')
        )
        note = dailies[day].note if day in dailies else ''
        commission = (collected * rate / Decimal('100')).quantize(CENTS)
        day_advances = advances_by_date.get(day, [])
        advances = sum(
            (v.amount for v in day_advances), Decimal('0.00')
        )
        rows.append({
            'date': day,
            'note': note,
            'collected': collected,
            'commission': commission,
            'advances': advances,
            'balance': commission - advances,
            'vales': day_advances,
        })
        total_collected += collected
        total_advances += advances

    total_commission = (
        total_collected * rate / Decimal('100')
    ).quantize(CENTS)
    return {
        'start': start,
        'end': end,
        'rows': rows,
        'total_collected': total_collected,
        'total_commission': total_commission,
        'total_advances': total_advances,
        'balance': total_commission - total_advances,
    }


@transaction.atomic
def close_cycle(collector, reference=None, closed_by=None):
    '''Snapshot a collector's cycle totals as a settled payout.'''
    report = cycle_report(collector, reference)
    close, _ = CollectionCycleClose.objects.update_or_create(
        collector=collector,
        start_date=report['start'],
        defaults={
            'tenant_id': collector.tenant_id,
            'end_date': report['end'],
            'total_collected': report['total_collected'],
            'total_commission': report['total_commission'],
            'total_advances': report['total_advances'],
            'balance': report['balance'],
            'closed_at': timezone.now(),
            'closed_by': closed_by,
        },
    )
    return close
