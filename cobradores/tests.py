from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from clientes.models import Customer
from pagamentos.models import Payment
from pagamentos.services import register_payment
from tenants.models import Tenant
from vendas.models import Sale
from vendas.services import generate_installment_plan

from .models import Cobrador, CollectionCycleClose, DailyCollection, Vale
from .services import close_cycle, cycle_bounds, cycle_report

User = get_user_model()


class CycleBoundsTests(TestCase):
    def test_mid_cycle(self):
        self.assertEqual(cycle_bounds(date(2026, 6, 20)),
                         (date(2026, 6, 15), date(2026, 7, 14)))

    def test_before_the_15th_belongs_to_previous_cycle(self):
        self.assertEqual(cycle_bounds(date(2026, 6, 10)),
                         (date(2026, 5, 15), date(2026, 6, 14)))

    def test_december_wraps_to_january(self):
        self.assertEqual(cycle_bounds(date(2026, 12, 20)),
                         (date(2026, 12, 15), date(2027, 1, 14)))


class CycleReportTests(TestCase):
    def setUp(self):
        self.tenant = Tenant.objects.create(name='Loja A')
        self.collector = Cobrador.objects.create(
            tenant=self.tenant, name='Neguin'
        )

    def test_report_totals_and_balance(self):
        day = date(2026, 6, 20)
        DailyCollection.objects.create(
            tenant=self.tenant, collector=self.collector, date=day,
            amount_collected=Decimal('1000.00'), note='dia cheio',
        )
        Vale.objects.create(
            tenant=self.tenant, collector=self.collector, date=day,
            description='vale', amount=Decimal('50.00'),
        )
        report = cycle_report(self.collector, day)
        self.assertEqual(report['start'], date(2026, 6, 15))
        self.assertEqual(report['total_collected'], Decimal('1000.00'))
        self.assertEqual(report['total_commission'], Decimal('80.00'))
        self.assertEqual(report['total_advances'], Decimal('50.00'))
        self.assertEqual(report['balance'], Decimal('30.00'))

    def test_close_cycle_snapshots_totals(self):
        day = date(2026, 6, 20)
        DailyCollection.objects.create(
            tenant=self.tenant, collector=self.collector, date=day,
            amount_collected=Decimal('500.00'),
        )
        close = close_cycle(self.collector, day)
        self.assertEqual(close.total_collected, Decimal('500.00'))
        self.assertEqual(close.total_commission, Decimal('40.00'))
        self.assertEqual(close.balance, Decimal('40.00'))
        self.assertEqual(CollectionCycleClose.objects.count(), 1)


class PaymentUpdatesDailyTests(TestCase):
    def test_registering_a_payment_updates_the_daily_ledger(self):
        tenant = Tenant.objects.create(name='Loja A')
        collector = Cobrador.objects.create(tenant=tenant, name='Pinto')
        customer = Customer.objects.create(tenant=tenant, full_name='Cli')
        sale = Sale.objects.create(
            tenant=tenant, customer=customer, collector=collector,
            payment_method=Sale.PaymentMethod.INSTALLMENT,
            total_amount=Decimal('300.00'), installments_count=1,
            first_due_date=date(2026, 7, 1),
        )
        generate_installment_plan(sale)
        installment = sale.installments.first()
        register_payment(sale=sale, amount=Decimal('120.00'),
                         method=Payment.Method.CASH, installment=installment)

        today = timezone.localdate()
        daily = DailyCollection.objects.get(collector=collector, date=today)
        self.assertEqual(daily.amount_collected, Decimal('120.00'))


class CobradorViewTests(TestCase):
    def setUp(self):
        self.tenant = Tenant.objects.create(name='Loja A')
        self.user = User.objects.create_user('gestor', password='pwd12345',
                                              tenant=self.tenant)
        self.collector = Cobrador.objects.create(
            tenant=self.tenant, name='Neguin'
        )
        self.client.force_login(self.user)

    def test_list_and_detail_render(self):
        self.assertEqual(
            self.client.get(reverse('cobradores:list')).status_code, 200
        )
        self.assertEqual(
            self.client.get(reverse('cobradores:detail',
                                    kwargs={'pk': self.collector.pk})
                            ).status_code, 200
        )

    def test_add_vale(self):
        response = self.client.post(
            reverse('cobradores:add_vale', kwargs={'pk': self.collector.pk}),
            {'date': '2026-06-20', 'description': 'remédio',
             'amount': '40.00'},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.collector.advances.count(), 1)

    def test_close_cycle(self):
        DailyCollection.objects.create(
            tenant=self.tenant, collector=self.collector,
            date=date(2026, 6, 20), amount_collected=Decimal('200.00'),
        )
        response = self.client.post(
            reverse('cobradores:close_cycle',
                    kwargs={'pk': self.collector.pk}),
            {'ref': '2026-06-20'},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.collector.cycle_closes.count(), 1)

    def test_other_tenant_collector_not_visible(self):
        other = Tenant.objects.create(name='Loja B')
        foreign = Cobrador.objects.create(tenant=other, name='Outro')
        response = self.client.get(
            reverse('cobradores:detail', kwargs={'pk': foreign.pk})
        )
        self.assertEqual(response.status_code, 404)
