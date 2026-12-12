import datetime
from unittest import mock

from django.db import IntegrityError, transaction
from django.test import SimpleTestCase
from django.utils import timezone
from rest_framework import serializers

from common.testing import APITest, User, make_addon, make_discount, make_mode_plan, make_participant, register
from core.models import Event
from participant.models import AddonPurchase, Participation, ParticipationPlan
from payment import pricing
from payment.gateway import Transaction, TransactionStatus
from payment.mode_changes import mark_refunded
from payment.models import ModeChange, PaymentRequest, PaymentRequestAddon, PaymentStatus
from payment.validators import normalize_card_number, normalize_iban

CARD = '4111 1111 1111 1111'
IBAN = 'IR82 0540 1026 8002 0817 9090 02'
REFUND = {'refund_card_number': CARD, 'refund_iban': IBAN, 'refund_account_holder': 'Ada Lovelace'}


def make_upcoming_event() -> Event:
    start = timezone.localdate() + datetime.timedelta(days=10)
    return Event.objects.create(name='WSS', order=11, starting_date=start, ending_date=start)


class ModeChangeTest(APITest):
    def setUp(self):
        super().setUp()
        self.event = make_upcoming_event()
        # The organisers allow online → in-person upgrades and in-person → online downgrades.
        self.online = make_mode_plan(self.event, price=2_000_000, name='Online', allow_mode_upgrade=True)
        self.in_person = make_mode_plan(self.event, price=3_000_000, name='In Person', allow_mode_downgrade=True)
        self.participant = make_participant()
        self.authenticate(self.participant)
        patcher = mock.patch('payment.mode_changes.PaymentGateway')
        self.gateway = patcher.start().return_value
        self.addCleanup(patcher.stop)
        self.gateway.create_transaction.return_value = Transaction(order_id='order-1', redirect_url='https://bank/1')
        self.url = f'/api/payment/mode-change/{self.event.pk}/'

    def register_paid(self, plan, discount=None) -> Participation:
        # Recorded like checkout does (PaymentRequest.mode_paid).
        payment = PaymentRequest.objects.create(
            participant=self.participant, discount=discount, mode_paid=pricing.mode_price(plan, discount)
        )
        payment.plans.set([plan])
        payment.set_status(PaymentStatus.PAID)
        return register(self.participant, plan)

    def quote(self, plan):
        return self.client.post(f'{self.url}quote/', {'plan': plan.pk}, format='json')

    def change(self, plan, **body):
        return self.client.post(self.url, {'plan': plan.pk, **body}, format='json')

    def verify(self, change_id, state=TransactionStatus.SUCCESS):
        self.gateway.status.return_value = state
        return self.client.get(f'/api/payment/verify/mode-change/{change_id}/')

    def plan_of(self, participation) -> ParticipationPlan:
        participation.refresh_from_db()
        return participation.plan


class UpgradeTests(ModeChangeTest):
    def test_pays_the_difference_under_the_original_percentage_discount(self):
        registration = self.register_paid(self.online, make_discount(self.event, percentage=20))

        quote = self.quote(self.in_person).json()
        self.assertEqual((quote['kind'], quote['amount_due'], quote['refund_amount']), ('upgrade', 800_000, 0))
        self.assertFalse(quote['applies_immediately'])

        response = self.change(self.in_person)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()['redirect_url'], 'https://bank/1')
        self.assertEqual(self.gateway.create_transaction.call_args.kwargs['amount'], 800_000)
        self.assertEqual(self.plan_of(registration), self.online)  # nothing moves before the bank confirms

        verified = self.verify(response.json()['change']['id'])
        self.assertEqual(verified.json()['status'], 'completed')
        self.assertEqual(self.plan_of(registration), self.in_person)
        self.assertEqual(Participation.objects.filter(participant=self.participant).count(), 1)

    def test_a_fixed_amount_discount_is_not_taken_off_twice(self):
        self.register_paid(self.online, make_discount(self.event, amount=500_000))
        self.assertEqual(self.quote(self.in_person).json()['amount_due'], 1_000_000)

    def test_the_discount_is_reused_without_spending_a_use(self):
        discount = make_discount(self.event, percentage=20, count=0)  # its last use went to the registration
        self.register_paid(self.online, discount)
        self.assertEqual(self.quote(self.in_person).json()['amount_due'], 800_000)

    def test_a_free_registration_pays_the_full_difference(self):
        self.register_paid(self.online, make_discount(self.event, percentage=100))
        self.assertEqual(self.quote(self.in_person).json()['amount_due'], 1_000_000)

    def test_a_registration_added_by_hand_pays_the_full_difference(self):
        register(self.participant, self.online)
        self.assertEqual(self.quote(self.in_person).json()['amount_due'], 1_000_000)

    def test_a_failed_payment_changes_nothing(self):
        registration = self.register_paid(self.online)
        change_id = self.change(self.in_person).json()['change']['id']
        self.assertEqual(self.verify(change_id, TransactionStatus.FAILED).json()['status'], 'failed')
        self.assertEqual(self.plan_of(registration), self.online)

    def test_verification_is_idempotent(self):
        self.register_paid(self.online)
        change_id = self.change(self.in_person).json()['change']['id']
        self.verify(change_id)
        self.verify(change_id)
        self.assertEqual(self.gateway.status.call_count, 1)

    def test_an_unsettled_payment_blocks_another_change(self):
        self.register_paid(self.online)
        self.change(self.in_person)
        self.gateway.status.return_value = TransactionStatus.INITIATED
        response = self.change(self.in_person)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.error_codes(response), ['mode_change_pending'])

    def test_a_payment_confirmed_late_is_applied_before_the_next_change(self):
        registration = self.register_paid(self.online)
        self.change(self.in_person)  # the participant never came back from the bank
        self.gateway.status.return_value = TransactionStatus.SUCCESS

        response = self.change(self.online, **REFUND)

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()['change']['refund_amount'], 1_000_000)
        self.assertEqual(self.plan_of(registration), self.online)
        self.assertEqual(ModeChange.objects.filter(status=ModeChange.Status.COMPLETED).count(), 2)


class DowngradeTests(ModeChangeTest):
    def test_needs_bank_details_for_a_refund(self):
        self.register_paid(self.in_person)
        response = self.change(self.online, refund_card_number=CARD)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            sorted(error['attr'] for error in response.json()['errors']), ['refund_account_holder', 'refund_iban']
        )
        self.assertFalse(ModeChange.objects.exists())

    def test_applies_at_once_and_records_the_refund_owed(self):
        registration = self.register_paid(self.in_person, make_discount(self.event, percentage=20))

        quote = self.quote(self.online).json()
        self.assertEqual((quote['kind'], quote['amount_due'], quote['refund_amount']), ('downgrade', 0, 800_000))
        self.assertTrue(quote['applies_immediately'])
        self.assertTrue(quote['requires_refund_details'])

        response = self.change(self.online, **REFUND)

        self.assertEqual(response.status_code, 201)
        body = response.json()
        self.assertIsNone(body['redirect_url'])
        self.assertEqual(body['change']['status'], 'completed')
        self.assertEqual(body['change']['refund_card_last4'], '1111')
        self.assertNotIn('refund_iban', body['change'])
        self.assertFalse(body['change']['refunded'])
        self.assertEqual(self.plan_of(registration), self.online)
        change = ModeChange.objects.get()
        self.assertEqual((change.refund_card_number, change.refund_iban), ('4111111111111111', IBAN.replace(' ', '')))
        self.gateway.create_transaction.assert_not_called()

    def test_a_free_registration_gets_nothing_back(self):
        self.register_paid(self.in_person, make_discount(self.event, percentage=100))
        quote = self.quote(self.online).json()
        self.assertEqual(quote['refund_amount'], 0)
        self.assertFalse(quote['requires_refund_details'])
        self.assertEqual(self.change(self.online).status_code, 201)

    def test_refunds_what_an_upgrade_after_a_free_registration_cost(self):
        self.register_paid(self.online, make_discount(self.event, percentage=100))
        self.verify(self.change(self.in_person).json()['change']['id'])  # paid the full 1,000,000

        self.assertEqual(self.quote(self.online).json()['refund_amount'], 1_000_000)

    def test_rejects_invalid_bank_details(self):
        self.register_paid(self.in_person)
        response = self.change(
            self.online, **{**REFUND, 'refund_card_number': '4111111111111112', 'refund_iban': 'IR00'}
        )
        self.assertEqual(sorted(self.error_codes(response)), ['invalid_card_number', 'invalid_iban'])


class AddonTests(ModeChangeTest):
    def setUp(self):
        super().setUp()
        self.lunch = make_addon(self.in_person, price=400_000, name='Lunch', discountable=True, max_per_participant=3)
        self.registration = self.register_paid(self.in_person, make_discount(self.event, percentage=25))
        payment = PaymentRequest.objects.get(participant=self.participant)
        PaymentRequestAddon.objects.create(payment=payment, addon=self.lunch, quantity=2, paid=600_000)
        self.purchase = AddonPurchase.objects.create(
            participant=self.participant, addon=self.lunch, quantity=2, payment=payment
        )
        self.set_policy(ParticipationPlan.ADDONS_REFUND)

    def set_policy(self, policy):
        ParticipationPlan.objects.filter(pk=self.in_person.pk).update(addons_on_mode_change=policy)

    def test_kept_by_default(self):
        plan = make_mode_plan(self.event, name='Hybrid')
        self.assertEqual(plan.addons_on_mode_change, ParticipationPlan.ADDONS_KEEP)

    def test_refund(self):
        quote = self.quote(self.online).json()
        # Mode: (3,000,000 - 2,000,000) × 75%; lunch: 2 × 400,000 × 75%.
        self.assertEqual(quote['refund_amount'], 750_000 + 600_000)
        self.assertEqual(quote['addon_refunds'], [{'addon': self.lunch.pk, 'quantity': 2, 'amount': 600_000}])

        self.change(self.online, **REFUND)

        self.assertFalse(AddonPurchase.objects.exists())
        refund = ModeChange.objects.get().addon_refunds.get()
        self.assertEqual((refund.addon, refund.quantity, refund.amount), (self.lunch, 2, 600_000))

    def test_keep(self):
        self.set_policy(ParticipationPlan.ADDONS_KEEP)
        self.assertEqual(self.quote(self.online).json()['refund_amount'], 750_000)
        self.change(self.online, **REFUND)
        self.assertTrue(AddonPurchase.objects.filter(pk=self.purchase.pk).exists())

    def test_block(self):
        self.set_policy(ParticipationPlan.ADDONS_BLOCK)
        response = self.change(self.online, **REFUND)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.error_codes(response), ['addons_block_mode_change'])
        self.assertEqual(self.plan_of(self.registration), self.in_person)

    def test_units_added_by_hand_are_removed_without_a_refund(self):
        AddonPurchase.objects.filter(pk=self.purchase.pk).update(payment=None)
        self.assertEqual(self.quote(self.online).json()['addon_refunds'][0]['amount'], 0)

    def test_an_add_on_without_a_price_snapshot_is_not_refunded(self):
        PaymentRequestAddon.objects.update(paid=None)
        self.assertEqual(self.quote(self.online).json()['addon_refunds'][0]['amount'], 0)


class SwitchTests(ModeChangeTest):
    def test_both_are_off_for_a_new_plan(self):
        plan = make_mode_plan(self.event, name='Hybrid')
        self.assertEqual((plan.allow_mode_upgrade, plan.allow_mode_downgrade), (False, False))

    def assert_disabled(self, response):
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.error_codes(response), ['mode_change_disabled'])
        self.assertFalse(ModeChange.objects.exists())

    def test_upgrade_needs_the_current_plans_switch(self):
        registration = self.register_paid(self.online)
        ParticipationPlan.objects.filter(pk=self.online.pk).update(allow_mode_upgrade=False)
        self.assert_disabled(self.quote(self.in_person))
        self.assert_disabled(self.change(self.in_person))
        self.assertEqual(self.plan_of(registration), self.online)

    def test_downgrade_needs_the_current_plans_switch(self):
        self.register_paid(self.online)
        cheaper = make_mode_plan(self.event, price=1_000_000, name='Recorded')
        # Online allows upgrades only; the target's own switches do not matter.
        ParticipationPlan.objects.filter(pk=cheaper.pk).update(allow_mode_upgrade=True, allow_mode_downgrade=True)
        self.assert_disabled(self.change(cheaper, **REFUND))

    def test_the_target_plans_switches_do_not_matter(self):
        self.register_paid(self.online)
        ParticipationPlan.objects.filter(pk=self.in_person.pk).update(allow_mode_downgrade=False)
        self.assertEqual(self.quote(self.in_person).status_code, 200)


class RulesTests(ModeChangeTest):
    def test_closed_once_the_edition_starts(self):
        self.register_paid(self.online)
        Event.objects.filter(pk=self.event.pk).update(starting_date=timezone.localdate())
        response = self.quote(self.in_person)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.error_codes(response), ['mode_change_closed'])

    def test_requires_a_registration_in_the_edition(self):
        response = self.quote(self.in_person)
        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.error_codes(response), ['not_registered'])

    def test_target_must_be_another_open_mode_with_room(self):
        self.register_paid(self.online)
        ParticipationPlan.objects.filter(pk=self.online.pk).update(allow_mode_downgrade=True)
        self.online.refresh_from_db()
        other_edition = make_mode_plan(make_upcoming_event_elsewhere(), name='Elsewhere')
        closed = make_mode_plan(self.event, name='Hybrid', is_open=False)
        full = make_mode_plan(self.event, name='VIP', capacity=1)
        register(make_participant(), full)
        for plan, code in (
            (self.online, 'same_plan'),
            (other_edition, 'invalid_plan'),
            (closed, 'plan_closed'),
            (full, 'plan_full'),
        ):
            with self.subTest(code=code):
                self.assertEqual(self.error_codes(self.quote(plan)), [code])

    def test_lists_the_participants_changes(self):
        self.register_paid(self.in_person)
        self.change(self.online, **REFUND)
        [change] = self.client.get(self.url).json()
        self.assertEqual((change['kind'], change['refund_amount']), ('downgrade', 1_000_000))


def make_upcoming_event_elsewhere() -> Event:
    start = timezone.localdate() + datetime.timedelta(days=10)
    return Event.objects.create(name='WSS', order=12, starting_date=start, ending_date=start)


class RefundBookkeepingTests(ModeChangeTest):
    def setUp(self):
        super().setUp()
        self.register_paid(self.in_person)
        self.change(self.online, **REFUND)
        self.change_ = ModeChange.objects.get()
        self.admin = User.objects.create_superuser('admin', 'admin@example.com', 'pw')

    def test_marks_a_refund_once(self):
        changes = ModeChange.objects.all()
        self.assertEqual(mark_refunded(changes, by=self.admin, reference='TX-1'), 1)
        self.assertEqual(mark_refunded(changes, by=self.admin, reference='TX-2'), 0)
        self.change_.refresh_from_db()
        self.assertEqual((self.change_.refund_reference, self.change_.refunded_by), ('TX-1', self.admin))
        self.assertTrue(self.client.get(self.url).json()[0]['refunded'])

    def test_the_admin_action(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            '/admin/payment/modechange/',
            {'action': 'mark_refund_paid', '_selected_action': [self.change_.pk], 'apply': '1', 'reference': 'TX-9'},
        )
        self.assertEqual(response.status_code, 302)
        self.change_.refresh_from_db()
        self.assertIsNotNone(self.change_.refunded_at)

    def test_cannot_mark_a_change_that_owes_nothing(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            ModeChange.objects.filter(pk=self.change_.pk).update(refund_amount=0, refunded_at=timezone.now())


class PricingAndValidatorTests(SimpleTestCase):
    def test_mode_price(self):
        plan = ParticipationPlan(price=2_000_000)
        self.assertEqual(pricing.mode_price(plan, None), 2_000_000)
        self.assertEqual(pricing.mode_price(plan, mock.Mock(amount=500_000, percentage=0)), 1_500_000)
        self.assertEqual(pricing.mode_price(plan, mock.Mock(amount=0, percentage=20)), 1_600_000)

    def test_fixed_amounts_never_come_off_add_ons(self):
        addon = mock.Mock(price=100_000, discountable=True)
        self.assertEqual(pricing.addon_paid(addon, 2, mock.Mock(amount=50_000, percentage=0)), 200_000)
        self.assertEqual(pricing.addon_paid(addon, 2, mock.Mock(amount=0, percentage=50)), 100_000)
        addon.discountable = False
        self.assertEqual(pricing.addon_paid(addon, 2, mock.Mock(amount=0, percentage=50)), 200_000)

    def test_card_numbers(self):
        self.assertEqual(normalize_card_number('۴۱۱۱-۱۱۱۱-۱۱۱۱-۱۱۱۱'), '4111111111111111')
        for bad in ('4111111111111112', '411111111111111', 'abcd'):
            with self.subTest(bad=bad), self.assertRaises(serializers.ValidationError):
                normalize_card_number(bad)

    def test_ibans(self):
        self.assertEqual(normalize_iban('820540102680020817909002'), 'IR820540102680020817909002')
        self.assertEqual(normalize_iban('ir82 0540 1026 8002 0817 9090 02'), 'IR820540102680020817909002')
        for bad in ('IR830540102680020817909002', 'DE89370400440532013000', 'IR82'):
            with self.subTest(bad=bad), self.assertRaises(serializers.ValidationError):
                normalize_iban(bad)
