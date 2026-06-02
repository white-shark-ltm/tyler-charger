from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from clientes.models import Customer
from cobradores.models import Cobrador
from tenants.models import Tenant
from vendas.models import Sale
from vendas.services import generate_installment_plan

from .models import Installment, Payment
from .services import register_payment

User = get_user_model()


class RegisterPaymentServiceTests(TestCase):
    def setUp(self):
        self.tenant = Tenant.objects.create(name='Loja A')
        self.customer = Customer.objects.create(
            tenant=self.tenant, full_name='Cliente A'
        )
        self.collector = Cobrador.objects.create(
            tenant=self.tenant, name='Cobrador A'
        )
        self.sale = Sale.objects.create(
            tenant=self.tenant, customer=self.customer,
            collector=self.collector,
            payment_method=Sale.PaymentMethod.INSTALLMENT,
            total_amount=Decimal('900.00'), down_payment=Decimal('0.00'),
            installments_count=3, first_due_date=date(2026, 7, 1),
        )
        generate_installment_plan(self.sale)

    def test_payment_is_attributed_to_collector(self):
        installment = self.sale.installments.get(number=1)
        payment = register_payment(
            sale=self.sale, amount=installment.amount,
            method=Payment.Method.PIX, installment=installment,
        )
        self.assertEqual(payment.collector_id, self.collector.pk)

    def test_paying_an_installment_marks_it_paid(self):
        installment = self.sale.installments.get(number=1)
        register_payment(sale=self.sale, amount=installment.amount,
                         method=Payment.Method.PIX, installment=installment)
        installment.refresh_from_db()
        self.sale.refresh_from_db()
        self.assertEqual(installment.status, Installment.Status.PAID)
        self.assertIsNotNone(installment.paid_at)
        # Sale still open while other installments remain.
        self.assertEqual(self.sale.status, Sale.Status.OPEN)

    def test_sale_becomes_paid_when_fully_settled(self):
        for number in (1, 2, 3):
            installment = self.sale.installments.get(number=number)
            register_payment(sale=self.sale, amount=installment.amount,
                             method=Payment.Method.CASH,
                             installment=installment)
        self.sale.refresh_from_db()
        self.assertEqual(self.sale.status, Sale.Status.PAID)
        self.assertEqual(self.sale.balance, Decimal('0.00'))

    def test_partial_payment_keeps_installment_pending(self):
        installment = self.sale.installments.get(number=1)
        register_payment(sale=self.sale, amount=Decimal('100.00'),
                         method=Payment.Method.CASH, installment=installment)
        installment.refresh_from_db()
        self.assertEqual(installment.status, Installment.Status.PENDING)
        self.assertEqual(installment.balance, Decimal('200.00'))

    def test_payment_for_foreign_installment_is_rejected(self):
        other_sale = Sale.objects.create(
            tenant=self.tenant, customer=self.customer,
            payment_method=Sale.PaymentMethod.INSTALLMENT,
            total_amount=Decimal('100.00'), installments_count=1,
            first_due_date=date(2026, 7, 1),
        )
        generate_installment_plan(other_sale)
        foreign = other_sale.installments.first()
        with self.assertRaises(ValueError):
            register_payment(sale=self.sale, amount=Decimal('10.00'),
                             method=Payment.Method.CASH, installment=foreign)


class RegisterPaymentViewTests(TestCase):
    def setUp(self):
        self.tenant = Tenant.objects.create(name='Loja A')
        self.user = User.objects.create_user('vendedor', password='pwd12345',
                                              tenant=self.tenant)
        self.customer = Customer.objects.create(
            tenant=self.tenant, full_name='Cliente A'
        )
        self.sale = Sale.objects.create(
            tenant=self.tenant, customer=self.customer,
            payment_method=Sale.PaymentMethod.INSTALLMENT,
            total_amount=Decimal('600.00'), installments_count=2,
            first_due_date=date(2026, 8, 1),
        )
        generate_installment_plan(self.sale)
        self.client.force_login(self.user)

    def test_register_payment_via_post(self):
        installment = self.sale.installments.get(number=1)
        response = self.client.post(
            reverse('pagamentos:register', kwargs={'sale_pk': self.sale.pk}),
            {'installment': installment.pk, 'amount': '300.00',
             'method': 'pix'},
        )
        self.assertRedirects(response, reverse('vendas:detail',
                                               kwargs={'pk': self.sale.pk}))
        installment.refresh_from_db()
        self.assertEqual(installment.status, Installment.Status.PAID)
        self.assertEqual(self.sale.payments.count(), 1)

    def test_cannot_pay_into_another_tenants_sale(self):
        other_tenant = Tenant.objects.create(name='Loja B')
        other_customer = Customer.objects.create(
            tenant=other_tenant, full_name='Cliente B'
        )
        other_sale = Sale.objects.create(
            tenant=other_tenant, customer=other_customer,
            payment_method=Sale.PaymentMethod.CASH,
            total_amount=Decimal('50.00'),
        )
        response = self.client.post(
            reverse('pagamentos:register',
                    kwargs={'sale_pk': other_sale.pk}),
            {'amount': '50.00', 'method': 'cash'},
        )
        self.assertEqual(response.status_code, 404)
        self.assertEqual(other_sale.payments.count(), 0)
