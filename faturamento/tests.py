from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from cobradores.models import Cobrador, DailyCollection, Vale
from tenants.models import Tenant

from .models import BillingPeriod
from .services import compute_period, year_report

User = get_user_model()


class ComputePeriodTests(TestCase):
    def setUp(self):
        self.tenant = Tenant.objects.create(name='Loja A')
        # Two collectors with different commission rates.
        self.neguin = Cobrador.objects.create(
            tenant=self.tenant, name='Neguin',
            commission_rate=Decimal('8.00'),
        )
        self.pinto = Cobrador.objects.create(
            tenant=self.tenant, name='Pinto',
            commission_rate=Decimal('10.00'),
        )

    def test_aggregates_across_collectors_with_their_own_rates(self):
        day = date(2026, 6, 20)
        DailyCollection.objects.create(
            tenant=self.tenant, collector=self.neguin, date=day,
            amount_collected=Decimal('1000.00'),
        )
        DailyCollection.objects.create(
            tenant=self.tenant, collector=self.pinto, date=day,
            amount_collected=Decimal('2000.00'),
        )
        Vale.objects.create(
            tenant=self.tenant, collector=self.neguin, date=day,
            amount=Decimal('100.00'),
        )
        data = compute_period(self.tenant, date(2026, 6, 15),
                              date(2026, 7, 14))
        # 1000*8% + 2000*10% = 80 + 200 = 280
        self.assertEqual(data['total_collected'], Decimal('3000.00'))
        self.assertEqual(data['total_commission'], Decimal('280.00'))
        self.assertEqual(data['total_advances'], Decimal('100.00'))
        self.assertEqual(data['net'], Decimal('2720.00'))


class YearReportTests(TestCase):
    def setUp(self):
        self.tenant = Tenant.objects.create(name='Loja A')
        self.collector = Cobrador.objects.create(
            tenant=self.tenant, name='Neguin',
        )

    def test_persists_billing_periods_and_year_total(self):
        DailyCollection.objects.create(
            tenant=self.tenant, collector=self.collector,
            date=date(2026, 4, 20), amount_collected=Decimal('5000.00'),
        )
        report = year_report(self.tenant, 2026)
        self.assertEqual(len(report['periods']), 12)
        self.assertEqual(report['totals']['total_collected'],
                         Decimal('5000.00'))
        self.assertEqual(report['totals']['total_commission'],
                         Decimal('400.00'))
        # All 12 cycles persisted as BillingPeriod snapshots.
        self.assertEqual(BillingPeriod.objects.count(), 12)
        april = BillingPeriod.objects.get(start_date=date(2026, 4, 15))
        self.assertEqual(april.total_collected, Decimal('5000.00'))


class FaturamentoViewTests(TestCase):
    def setUp(self):
        self.tenant = Tenant.objects.create(name='Loja A')
        self.user = User.objects.create_user('gestor', password='pwd12345',
                                              tenant=self.tenant)
        self.client.force_login(self.user)

    def test_report_renders(self):
        response = self.client.get(
            reverse('faturamento:report') + '?year=2026'
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Faturamento')
