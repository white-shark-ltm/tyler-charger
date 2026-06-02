'''Reusable view mixins for tenant-aware, login-protected pages.'''

from django.contrib.auth.mixins import LoginRequiredMixin


class TenantViewMixin(LoginRequiredMixin):
    '''Expose the logged-in user's active tenant to views/templates.

    Tenant-bound users only ever see their own store's data. Global staff
    (no tenant) see everything, which keeps the platform admin usable.
    '''

    def get_active_tenant(self):
        return self.request.user.tenant

    def scope(self, queryset):
        '''Filter ``queryset`` to the active tenant via its manager.

        Relies on each model manager providing ``for_tenant``.
        '''
        tenant = self.get_active_tenant()
        if tenant is None:
            return queryset
        return queryset.for_tenant(tenant)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['active_tenant'] = self.get_active_tenant()
        return context
