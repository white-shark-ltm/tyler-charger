from django.contrib import messages
from django.urls import reverse_lazy
from django.views.generic import CreateView, ListView

from accounts.mixins import TenantViewMixin

from .forms import CustomerForm
from .models import Customer


class CustomerListView(TenantViewMixin, ListView):
    model = Customer
    template_name = 'clientes/customer_list.html'
    context_object_name = 'customers'
    paginate_by = 20

    def get_queryset(self):
        queryset = self.scope(Customer.objects.all()).select_related('tenant')
        search = self.request.GET.get('q', '').strip()
        if search:
            queryset = queryset.filter(full_name__icontains=search)
        return queryset


class CustomerCreateView(TenantViewMixin, CreateView):
    model = Customer
    form_class = CustomerForm
    template_name = 'clientes/customer_form.html'
    success_url = reverse_lazy('clientes:list')

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.request.user
        return kwargs

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, 'Cliente cadastrado com sucesso.')
        return response
