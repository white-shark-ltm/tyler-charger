from decimal import Decimal

from django.db.models import Sum
from django.utils import timezone
from django.views.generic import TemplateView

from clientes.models import Customer
from pagamentos.models import Installment
from vendas.models import Sale

from .mixins import TenantViewMixin


class DashboardView(TenantViewMixin, TemplateView):
    '''Landing page with the key crediario figures for the active store.'''

    template_name = 'dashboard.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        today = timezone.localdate()

        sales = self.scope(Sale.objects.all())
        installments = self.scope(Installment.objects.all())

        receivable = installments.exclude(
            status__in=(
                Installment.Status.PAID,
                Installment.Status.CANCELLED,
            )
        ).aggregate(total=Sum('amount'))['total'] or Decimal('0.00')

        overdue = installments.overdue(today)

        context.update(
            customers_count=self.scope(Customer.objects.all()).count(),
            open_sales_count=sales.filter(
                status=Sale.Status.OPEN
            ).count(),
            overdue_count=overdue.count(),
            overdue_total=overdue.aggregate(
                total=Sum('amount')
            )['total'] or Decimal('0.00'),
            receivable_total=receivable,
            recent_sales=sales.select_related('customer')[:8],
        )
        return context
