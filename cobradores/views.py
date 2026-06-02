from datetime import datetime, timedelta

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views.generic import CreateView, DetailView, FormView, ListView

from accounts.mixins import TenantViewMixin

from .forms import CobradorForm, ValeForm
from .models import Cobrador
from .services import close_cycle, cycle_report


def _parse_ref(request):
    '''Read the cycle reference date from ``?ref=YYYY-MM-DD`` (or today).'''
    raw = request.GET.get('ref') or request.POST.get('ref')
    if raw:
        try:
            return datetime.strptime(raw, '%Y-%m-%d').date()
        except ValueError:
            pass
    return timezone.localdate()


class CobradorListView(TenantViewMixin, ListView):
    model = Cobrador
    template_name = 'cobradores/cobrador_list.html'
    context_object_name = 'collectors'

    def get_queryset(self):
        return self.scope(Cobrador.objects.all()).select_related('tenant')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Attach the current cycle summary to each collector for the list.
        rows = []
        for collector in context['collectors']:
            report = cycle_report(collector)
            rows.append({'collector': collector, 'report': report})
        context['rows'] = rows
        return context


class CobradorCreateView(TenantViewMixin, CreateView):
    model = Cobrador
    form_class = CobradorForm
    template_name = 'cobradores/cobrador_form.html'
    success_url = reverse_lazy('cobradores:list')

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.request.user
        return kwargs

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, 'Cobrador cadastrado com sucesso.')
        return response


class CobradorDetailView(TenantViewMixin, DetailView):
    model = Cobrador
    template_name = 'cobradores/cobrador_detail.html'
    context_object_name = 'collector'

    def get_queryset(self):
        return self.scope(Cobrador.objects.all()).select_related('tenant')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        ref = _parse_ref(self.request)
        report = cycle_report(self.object, ref)
        context['report'] = report
        context['prev_ref'] = report['start'] - timedelta(days=1)
        context['next_ref'] = report['end'] + timedelta(days=1)
        context['vale_form'] = ValeForm(initial={'date': ref})
        context['closes'] = self.object.cycle_closes.all()[:6]
        return context


class AddValeView(TenantViewMixin, FormView):
    '''Register an advance for a collector, then return to the cycle view.'''

    form_class = ValeForm
    http_method_names = ('post',)

    def dispatch(self, request, *args, **kwargs):
        self.collector = get_object_or_404(
            self.scope(Cobrador.objects.all()), pk=kwargs['pk']
        )
        return super().dispatch(request, *args, **kwargs)

    def _detail_url(self, ref):
        url = reverse('cobradores:detail', kwargs={'pk': self.collector.pk})
        return f'{url}?ref={ref.isoformat()}'

    def form_valid(self, form):
        vale = form.save(commit=False)
        vale.collector = self.collector
        vale.tenant = self.collector.tenant
        vale.save()
        messages.success(self.request, 'Vale lançado com sucesso.')
        return redirect(self._detail_url(vale.date))

    def form_invalid(self, form):
        messages.error(self.request, 'Não foi possível lançar o vale.')
        return redirect(self._detail_url(_parse_ref(self.request)))


class CloseCycleView(TenantViewMixin, FormView):
    '''Snapshot the viewed cycle as a settled payout.'''

    http_method_names = ('post',)

    def post(self, request, *args, **kwargs):
        collector = get_object_or_404(
            self.scope(Cobrador.objects.all()), pk=kwargs['pk']
        )
        ref = _parse_ref(request)
        close = close_cycle(collector, ref, closed_by=request.user)
        messages.success(
            request,
            f'Ciclo fechado: saldo a pagar de R$ {close.balance}.',
        )
        url = reverse('cobradores:detail', kwargs={'pk': collector.pk})
        return redirect(f'{url}?ref={ref.isoformat()}')
