'''Business services for sales.

Kept out of the models so the rules stay explicit and easy to test, and
so views/admin/management commands all share one implementation.
'''

import calendar
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.utils import timezone

from .models import Sale


def _add_months(reference, months):
    '''Return ``reference`` shifted by ``months``, clamping the day.

    Avoids a hard dependency on ``python-dateutil`` for a simple monthly
    schedule (e.g. Jan 31 + 1 month -> Feb 28/29).
    '''
    month_index = reference.month - 1 + months
    year = reference.year + month_index // 12
    month = month_index % 12 + 1
    day = min(reference.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def _split_amount(total, parts):
    '''Split ``total`` into ``parts`` cent-accurate Decimal values.

    The rounding remainder is pushed onto the first installment, which is
    the usual Brazilian convention for crediario.
    '''
    cents = int(
        (total * 100).to_integral_value(rounding=ROUND_HALF_UP)
    )
    base, remainder = divmod(cents, parts)
    values = []
    for index in range(parts):
        value = base + (remainder if index == 0 else 0)
        values.append(Decimal(value) / Decimal('100'))
    return values


@transaction.atomic
def generate_installment_plan(sale, *, replace=False):
    '''Create the installment schedule (parcelas) for a financed sale.

    Splits :attr:`Sale.financed_amount` across ``installments_count``
    monthly due dates starting at ``first_due_date`` (today if unset).

    Returns the list of created installments. No-op (returns the existing
    ones) when a schedule is already present, unless ``replace=True``. A
    replace is refused if any installment already has payments, to avoid
    destroying financial history.
    '''
    # Imported lazily to keep the dependency direction one-way at import time.
    from pagamentos.models import Installment

    if sale.payment_method != Sale.PaymentMethod.INSTALLMENT:
        raise ValueError(
            'Installment plans can only be generated for credit sales.'
        )

    existing = list(sale.installments.all())
    if existing:
        if not replace:
            return existing
        if any(item.payments.exists() for item in existing):
            raise ValueError(
                'Cannot replace a schedule that already has payments.'
            )
        sale.installments.all().delete()

    count = sale.installments_count or 1
    start = sale.first_due_date or timezone.localdate()
    values = _split_amount(sale.financed_amount, count)

    installments = [
        Installment(
            sale=sale,
            collector_id=sale.collector_id,
            number=number,
            due_date=_add_months(start, number - 1),
            amount=values[number - 1],
        )
        for number in range(1, count + 1)
    ]
    Installment.objects.bulk_create(installments)
    return installments
