from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from clientes.models import Customer
from cobradores.models import Cobrador
from tenants.models import Tenant

from .models import Sale
from .services import _add_months, _split_amount, generate_installment_plan

User = get_user_model()


class InstallmentPlanServiceTests(TestCase):
    def setUp(self):
        self.tenant = Tenant.objects.create(name='Loja A')
        self.customer = Customer.objects.create(
            tenant=self.tenant, full_name='Cliente A'
        )

    def _credit_sale(self, total, down, count, due):
        return Sale.objects.create(
            tenant=self.tenant,
            customer=self.customer,
            payment_method=Sale.PaymentMethod.INSTALLMENT,
            total_amount=total,
            down_payment=down,
            installments_count=count,
            first_due_date=due,
        )

    def test_split_amount_is_cent_accurate(self):
        values = _split_amount(Decimal('1000.00'), 3)
        self.assertEqual(values, [Decimal('333.34'), Decimal('333.33'),
                                  Decimal('333.33')])
        self.assertEqual(sum(values), Decimal('1000.00'))

    def test_add_months_clamps_day(self):
        self.assertEqual(_add_months(date(2026, 1, 31), 1), date(2026, 2, 28))

    def test_plan_splits_financed_amount_over_monthly_due_dates(self):
        sale = self._credit_sale(Decimal('1000.00'), Decimal('100.00'), 3,
                                  date(2026, 7, 1))
        plan = generate_installment_plan(sale)
        self.assertEqual(len(plan), 3)
        self.assertEqual(sum(p.amount for p in plan), sale.financed_amount)
        self.assertEqual(
            [p.due_date for p in plan],
            [date(2026, 7, 1), date(2026, 8, 1), date(2026, 9, 1)],
        )

    def test_plan_is_idempotent_without_replace(self):
        sale = self._credit_sale(Decimal('300.00'), Decimal('0'), 3,
                                  date(2026, 7, 1))
        generate_installment_plan(sale)
        generate_installment_plan(sale)
        self.assertEqual(sale.installments.count(), 3)

    def test_plan_rejected_for_cash_sale(self):
        sale = Sale.objects.create(
            tenant=self.tenant, customer=self.customer,
            payment_method=Sale.PaymentMethod.CASH,
            total_amount=Decimal('100.00'),
        )
        with self.assertRaises(ValueError):
            generate_installment_plan(sale)


class SaleViewTests(TestCase):
    def setUp(self):
        self.tenant = Tenant.objects.create(name='Loja A')
        self.user = User.objects.create_user('vendedor', password='pwd12345',
                                              tenant=self.tenant)
        self.customer = Customer.objects.create(
            tenant=self.tenant, full_name='Cliente A'
        )
        self.collector = Cobrador.objects.create(
            tenant=self.tenant, name='Cobrador A'
        )
        self.client.force_login(self.user)

    def test_create_credit_sale_generates_plan(self):
        response = self.client.post(reverse('vendas:create'), {
            'customer': self.customer.pk,
            'collector': self.collector.pk,
            'payment_method': 'installment',
            'total_amount': '600.00',
            'down_payment': '0.00',
            'installments_count': '2',
            'first_due_date': '2026-08-01',
        })
        sale = Sale.objects.get(customer=self.customer)
        self.assertRedirects(response, reverse('vendas:detail',
                                               kwargs={'pk': sale.pk}))
        self.assertEqual(sale.installments.count(), 2)
        self.assertEqual(
            sum(i.amount for i in sale.installments.all()),
            Decimal('600.00'),
        )
        # Collector attribution flows down to the installments.
        self.assertTrue(all(i.collector_id == self.collector.pk
                            for i in sale.installments.all()))

    def test_credit_sale_requires_collector(self):
        response = self.client.post(reverse('vendas:create'), {
            'customer': self.customer.pk,
            'payment_method': 'installment',
            'total_amount': '600.00',
            'down_payment': '0.00',
            'installments_count': '2',
            'first_due_date': '2026-08-01',
        })
        self.assertEqual(response.status_code, 200)  # re-render with error
        self.assertFalse(Sale.objects.filter(customer=self.customer).exists())

    def test_other_tenant_sale_is_not_visible(self):
        other_tenant = Tenant.objects.create(name='Loja B')
        other_customer = Customer.objects.create(
            tenant=other_tenant, full_name='Cliente B'
        )
        sale = Sale.objects.create(
            tenant=other_tenant, customer=other_customer,
            payment_method=Sale.PaymentMethod.CASH,
            total_amount=Decimal('50.00'),
        )
        response = self.client.get(
            reverse('vendas:detail', kwargs={'pk': sale.pk})
        )
        self.assertEqual(response.status_code, 404)
