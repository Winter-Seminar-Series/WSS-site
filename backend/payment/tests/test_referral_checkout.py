from unittest import mock

from common.testing import (
    APITest,
    make_addon,
    make_event,
    make_mode_plan,
    make_participant,
    make_workshop_plan,
    register,
)
from participant.models import Participant
from participant.services import get_or_create_referral_code
from payment.gateway import Transaction
from payment.models import PaymentRequest, PaymentStatus


class ReferralCheckoutTest(APITest):
    def setUp(self):
        super().setUp()
        self.event = make_event()
        self.online = make_mode_plan(self.event, price=2_000_000)
        self.workshop = make_workshop_plan(self.event, price=500_000)
        self.referrer = make_participant()
        self.code = get_or_create_referral_code(self.referrer)
        self.participant = make_participant()
        self.authenticate(self.participant)
        patcher = mock.patch('payment.services.PaymentGateway')
        self.gateway = patcher.start().return_value
        self.addCleanup(patcher.stop)
        self.gateway.create_transaction.return_value = Transaction(order_id='order-1', redirect_url='https://bank/1')

    def body(self, plans, referral_code=None, addons=()):
        body = {'plans': [plan.pk for plan in plans], 'addons': list(addons)}
        if referral_code is not None:
            body['referral_code'] = referral_code
        return body

    def price(self, plans, referral_code=None, addons=()):
        return self.client.post('/api/payment/price/', self.body(plans, referral_code, addons), format='json')

    def checkout(self, plans, referral_code=None, addons=()):
        return self.client.post('/api/payment/create/', self.body(plans, referral_code, addons), format='json')

    def register_earlier(self, plans):
        for plan in plans:
            register(self.participant, plan)


class ReferralPriceTests(ReferralCheckoutTest):
    def test_a_valid_code_is_applied_and_changes_nothing_about_the_price(self):
        response = self.price([self.online], self.code)
        self.assertEqual(
            response.json(), {'total_price': 2_000_000, 'calculated_price': 2_000_000, 'referral_applied': True}
        )

    def test_without_a_code_nothing_is_applied(self):
        self.assertFalse(self.price([self.online]).json()['referral_applied'])
        self.assertFalse(self.price([self.online], '').json()['referral_applied'])

    def test_codes_are_case_and_space_insensitive(self):
        self.assertTrue(self.price([self.online], f'  {self.code.lower()} ').json()['referral_applied'])

    def test_unknown_codes_are_rejected(self):
        response = self.price([self.online], 'NOPE1234')
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['errors'][0]['code'], 'invalid_referral_code')
        self.assertEqual(response.json()['errors'][0]['attr'], 'referral_code')

    def test_your_own_code_is_rejected(self):
        own = get_or_create_referral_code(self.participant)
        response = self.price([self.online], own)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['errors'][0]['code'], 'self_referral')

    def test_ignored_once_registered_in_the_edition(self):
        self.register_earlier([self.online])
        response = self.price([self.workshop], 'NOPE1234')  # Ignored, so not even checked.
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()['referral_applied'])

    def test_a_registration_in_another_edition_does_not_matter(self):
        self.register_earlier([make_mode_plan(make_event(order=9))])
        self.assertTrue(self.price([self.online], self.code).json()['referral_applied'])

    def test_unpaid_earlier_payments_do_not_matter(self):
        payment = PaymentRequest.objects.create(participant=self.participant)
        payment.plans.set([self.online])
        payment.set_status(PaymentStatus.FAILED)
        self.assertTrue(self.price([self.online], self.code).json()['referral_applied'])

    def test_ignored_for_add_ons_alone(self):
        self.register_earlier([self.online])
        lunch = make_addon(self.online)
        response = self.price([], 'NOPE1234', [{'addon': lunch.pk, 'quantity': 1}])
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()['referral_applied'])


class ReferralCreatePaymentTests(ReferralCheckoutTest):
    def test_records_the_referrer_on_the_payment(self):
        response = self.checkout([self.online], self.code.lower())
        self.assertEqual(response.status_code, 201)
        self.assertEqual(PaymentRequest.objects.get().referrer, self.referrer)
        self.assertEqual(self.gateway.create_transaction.call_args.kwargs['amount'], 2_000_000)

    def test_old_request_bodies_still_work(self):
        response = self.checkout([self.online])
        self.assertEqual(response.status_code, 201)
        self.assertIsNone(PaymentRequest.objects.get().referrer)

    def test_unknown_and_own_codes_leave_nothing_behind(self):
        own = get_or_create_referral_code(self.participant)
        self.assertEqual(self.checkout([self.online], 'NOPE1234').json()['errors'][0]['code'], 'invalid_referral_code')
        self.assertEqual(self.checkout([self.online], own).json()['errors'][0]['code'], 'self_referral')
        self.assertFalse(PaymentRequest.objects.exists())

    def test_not_recorded_once_registered_in_the_edition(self):
        self.register_earlier([self.online])
        self.assertEqual(self.checkout([self.workshop], self.code).status_code, 201)
        self.assertIsNone(PaymentRequest.objects.latest('pk').referrer)

    def test_a_deleted_referrer_leaves_the_payment_in_place(self):
        self.checkout([self.online], self.code)
        Participant.objects.filter(pk=self.referrer.pk).delete()
        self.assertIsNone(PaymentRequest.objects.get().referrer)
