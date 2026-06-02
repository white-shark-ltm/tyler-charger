from django.utils import timezone
from django.views.generic import TemplateView

from accounts.mixins import TenantViewMixin

from .services import available_years, year_report


class FaturamentoView(TenantViewMixin, TemplateView):
    '''Consolidated billing report, month by month, for a chosen year.'''

    template_name = 'faturamento/report.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        tenant = self.get_active_tenant()

        years = available_years(tenant)
        try:
            year = int(self.request.GET.get('year', ''))
        except ValueError:
            year = years[0] if years else timezone.localdate().year

        context['report'] = year_report(tenant, year)
        context['years'] = years
        context['selected_year'] = year
        return context
