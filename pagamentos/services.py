'''Business services for payments.

Centralizes the side effects of receiving money: creating the payment and
recomputing both the installment and the sale status so the rest of the
app never has to keep those in sync by hand.
'''

from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from vendas.models import Sale

from .models import Installment, Payment


def recompute_installment_status(installment, *, save=True):
    '''Refresh an installment status from the payments applied to it.'''
    if installment.status == Installment.Status.CANCELLED:
        return installment.status

    paid = installment.amount_paid
    if installment.amount > 0 and paid >= installment.amount:
        installment.status = Installment.Status.PAID
        if installment.paid_at is None:
            installment.paid_at = timezone.now()
    else:
        installment.paid_at = None
        if installment.is_overdue():
            installment.status = Installment.Status.OVERDUE
        else:
            installment.status = Installment.Status.PENDING

    if save:
        installment.save(update_fields=('status', 'paid_at', 'updated_at'))
    return installment.status


def recompute_sale_status(sale, *, save=True):
    '''Mark a sale PAID once fully settled, otherwise keep it OPEN.

    Cancelled sales are left untouched.
    '''
    if sale.status == Sale.Status.CANCELLED:
        return sale.status

    if sale.total_amount > 0 and sale.balance <= Decimal('0.00'):
        sale.status = Sale.Status.PAID
    else:
        sale.status = Sale.Status.OPEN

    if save:
        sale.save(update_fields=('status', 'updated_at'))
    return sale.status


@transaction.atomic
def register_payment(
    *,
    sale,
    amount,
    method,
    installment=None,
    received_by=None,
    paid_at=None,
    notes='',
):
    '''Record a payment and reconcile the affected installment and sale.

    Returns the created :class:`pagamentos.models.Payment`.
    '''
    if installment is not None and installment.sale_id != sale.pk:
        raise ValueError('Installment does not belong to this sale.')

    # Attribute the payment to the responsible collector: the installment's
    # when paying a specific one, otherwise the sale's.
    if installment is not None and installment.collector_id is not None:
        collector_id = installment.collector_id
    else:
        collector_id = sale.collector_id

    payment = Payment.objects.create(
        sale=sale,
        installment=installment,
        collector_id=collector_id,
        amount=amount,
        method=method,
        paid_at=paid_at or timezone.now(),
        received_by=received_by,
        notes=notes,
    )

    if installment is not None:
        recompute_installment_status(installment)
    recompute_sale_status(sale)

    # Keep the collector's daily ledger in sync. Lazy import avoids a
    # circular dependency between the payments and cobradores apps.
    if collector_id is not None:
        from cobradores.services import recompute_daily

        day = timezone.localtime(payment.paid_at).date()
        recompute_daily(payment.collector, day)

    return payment
