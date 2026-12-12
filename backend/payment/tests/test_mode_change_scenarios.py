"""The harder mode-change scenarios: real paid amounts, prices edited after payment, re-upgrades, integration failures,
licences, the admin pages, concurrent requests and the price backfill."""

import io
import threading
from unittest import mock

from django.core.management import CommandError, call_command
from django.db import close_old_connections, connection
from django.test import SimpleTestCase, TransactionTestCase, override_settings

from common.exceptions import UpstreamError
from common.testing import (
    User,
    make_addon,
    make_discount,
    make_mode_plan,
    make_participant,
    make_workshop_plan,
    register,
)
from participant.models import AddonPurchase, Participation, ParticipationPlan
from payment import pricing
from payment.gateway import Transaction, TransactionStatus
from payment.mode_changes import RefundDetails, request_mode_change
from payment.models import ModeChange, PaymentRequest, PaymentRequestAddon, PaymentStatus
from core.tests.test_content import IN_MEMORY_STORAGE
from payment.tests.test_mode_change import REFUND, ModeChangeTest, make_upcoming_event
from spotplayer.models import SpotPlayerCourse, SpotPlayerLicense


def set_price(plan, price):
    ParticipationPlan.objects.filter(pk=plan.pk).update(price=price)
    plan.refresh_from_db()


class AllocationTests(SimpleTestCase):
    def setUp(self):
        self.mode = ParticipationPlan(pk=1, price=3_000_000, kind=ParticipationPlan.KIND_MODE)
        self.workshop = ParticipationPlan(pk=2, price=500_000, kind=ParticipationPlan.KIND_WORKSHOP)
        self.lunch = mock.Mock(pk=10, price=400_000, discountable=True)
        self.parking = mock.Mock(pk=11, price=100_000, discountable=False)
        self.lines = [pricing.OrderLine(self.lunch, 2), pricing.OrderLine(self.parking, 1)]

    def assert_adds_up(self, discount):
        plans = [self.mode, self.workshop]
        allocation = pricing.allocate(plans, discount, self.lines)
        quote = pricing.quote(plans, discount, self.lines)
        self.assertEqual(allocation.mode + sum(allocation.addons.values()) + self.workshop.price, quote.payable)
        return allocation

    def test_a_percentage_comes_off_every_discounted_item(self):
        allocation = self.assert_adds_up(mock.Mock(amount=0, percentage=25))
        self.assertEqual(allocation.mode, 2_250_000)
        self.assertEqual(allocation.addons, {10: 600_000, 11: 100_000})

    def test_rounding_goes_to_the_first_item(self):
        self.mode.price, self.lunch.price = 1_000_001, 333_333
        self.assert_adds_up(mock.Mock(amount=0, percentage=33))

    def test_a_fixed_amount_comes_off_the_mode_first(self):
        allocation = self.assert_adds_up(mock.Mock(amount=500_000, percentage=0))
        self.assertEqual((allocation.mode, allocation.addons[10]), (2_500_000, 800_000))

    def test_a_fixed_amount_larger_than_the_mode_moves_on_to_the_add_ons(self):
        allocation = self.assert_adds_up(mock.Mock(amount=3_500_000, percentage=0))
        self.assertEqual((allocation.mode, allocation.addons[10]), (0, 300_000))

    def test_without_a_discount(self):
        allocation = self.assert_adds_up(None)
        self.assertEqual((allocation.mode, allocation.addons), (3_000_000, {10: 800_000, 11: 100_000}))

    def test_an_edited_code_only_moves_the_discounted_items(self):
        # Production order 5402: in-person 11,000,000 under scu_cs (25% then, 30% now) plus lunch 5,800,000 at full
        # price. Today's prices give 7,700,000 + 5,800,000; the bank charged 14,050,000.
        allocation = pricing.Allocation(mode=7_700_000, addons={1: 5_800_000})
        scaled = pricing.scale(allocation, 0, 14_050_000, full_price_addons=[1])
        self.assertEqual((scaled.mode, scaled.addons), (8_250_000, {1: 5_800_000}))

    def test_workshops_keep_their_price(self):
        allocation = pricing.Allocation(mode=3_000_000, addons={10: 1_000_000})
        scaled = pricing.scale(allocation, 500_000, 2_500_000)
        self.assertEqual((scaled.mode, scaled.addons), (1_500_000, {10: 500_000}))

    def test_rounding_still_adds_up(self):
        allocation = pricing.Allocation(mode=3_333_333, addons={10: 1_111_111, 11: 50_000})
        scaled = pricing.scale(allocation, 0, 4_000_001, full_price_addons=[11])
        self.assertEqual(scaled.mode + sum(scaled.addons.values()), 4_000_001)
        self.assertEqual(scaled.addons[11], 50_000)

    def test_full_price_items_worth_more_than_was_paid_rescale_everything(self):
        allocation = pricing.Allocation(mode=1_000_000, addons={1: 5_800_000})
        scaled = pricing.scale(allocation, 0, 3_400_000, full_price_addons=[1])
        self.assertEqual((scaled.mode, scaled.addons), (500_000, {1: 2_900_000}))

    def test_nothing_discounted_rescales_everything(self):
        scaled = pricing.scale(pricing.Allocation(mode=0, addons={1: 5_800_000}), 0, 5_000_000, full_price_addons=[1])
        self.assertEqual(scaled.addons, {1: 5_000_000})

    def test_unchanged_when_the_bank_agrees(self):
        allocation = pricing.Allocation(mode=3_000_000, addons={10: 800_000})
        self.assertEqual(pricing.scale(allocation, 0, 3_800_000), allocation)


class CheckoutSnapshotTests(ModeChangeTest):
    def test_checkout_records_what_each_item_cost(self):
        lunch = make_addon(self.online, price=400_000, discountable=True)
        make_discount(self.event, code='Q', percentage=25)
        with mock.patch('payment.services.PaymentGateway') as gateway:
            gateway.return_value.create_transaction.return_value = Transaction('o', 'https://bank')
            self.client.post(
                '/api/payment/create/',
                {'plans': [self.online.pk], 'addons': [{'addon': lunch.pk, 'quantity': 1}], 'discount_code': 'Q'},
                format='json',
            )
        payment = PaymentRequest.objects.get()
        self.assertEqual(payment.mode_paid, 1_500_000)
        self.assertEqual(payment.addon_lines.get().paid, 300_000)


class PaidAmountTests(ModeChangeTest):
    """Mode changes start from what was really paid, whatever the prices say today."""

    def register_with_snapshot(self, plan, mode_paid, discount=None):
        registration = self.register_paid(plan, discount)
        PaymentRequest.objects.filter(participant=self.participant).update(mode_paid=mode_paid)
        return registration

    def test_an_upgrade_after_a_price_rise_pays_against_what_was_paid(self):
        self.register_with_snapshot(self.online, 2_000_000)
        set_price(self.online, 2_500_000)  # Organisers raised the online price after this payment.
        self.assertEqual(self.quote(self.in_person).json()['amount_due'], 1_000_000)

    def test_a_downgrade_after_a_price_rise_refunds_what_was_paid(self):
        self.register_with_snapshot(self.in_person, 2_400_000, make_discount(self.event, percentage=20))
        set_price(self.in_person, 4_000_000)
        # Paid 2,400,000; online costs 1,600,000 under the same 20%.
        self.assertEqual(self.quote(self.online).json()['refund_amount'], 800_000)

    def test_an_add_on_is_refunded_at_what_was_paid(self):
        lunch = make_addon(self.in_person, price=400_000)
        self.register_with_snapshot(self.in_person, 3_000_000)
        payment = PaymentRequest.objects.get()
        PaymentRequestAddon.objects.create(payment=payment, addon=lunch, quantity=1, paid=350_000)
        AddonPurchase.objects.create(participant=self.participant, addon=lunch, quantity=1, payment=payment)
        lunch.price = 900_000
        lunch.save()
        ParticipationPlan.objects.filter(pk=self.in_person.pk).update(addons_on_mode_change=ParticipationPlan.ADDONS_REFUND)
        self.assertEqual(self.quote(self.online).json()['addon_refunds'][0]['amount'], 350_000)

    def test_without_a_snapshot_support_settles_it(self):
        self.register_paid(self.online)
        PaymentRequest.objects.update(mode_paid=None)
        response = self.quote(self.in_person)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.error_codes(response), ['mode_change_needs_support'])

    def test_a_snapshot_of_zero_is_a_free_registration(self):
        self.register_with_snapshot(self.online, 0, make_discount(self.event, percentage=100))
        self.assertEqual(self.quote(self.in_person).json()['amount_due'], 1_000_000)


class CautiousPricingTests(ModeChangeTest):
    """Production cases where a code or a plan was edited after payment: whichever reading costs the organisers less
    wins. Prices as in edition 11: online 5,000,000, in-person 11,000,000."""

    def setUp(self):
        super().setUp()
        set_price(self.online, 5_000_000)
        set_price(self.in_person, 11_000_000)

    def register_with_snapshot(self, plan, mode_paid, percentage):
        registration = self.register_paid(plan, make_discount(self.event, percentage=percentage))
        PaymentRequest.objects.filter(participant=self.participant).update(mode_paid=mode_paid)
        return registration

    def test_a_code_cut_after_payment_refunds_by_todays_smaller_discount(self):
        # nargespvq4: 40% when paid (6,600,000), 35% now. Online at 35% is 3,250,000, at 40% 3,000,000.
        self.register_with_snapshot(self.in_person, 6_600_000, 35)
        self.assertEqual(self.quote(self.online).json()['refund_amount'], 6_600_000 - 3_250_000)

    def test_a_code_raised_after_payment_refunds_by_the_share_really_paid(self):
        # scu_cs: 25% when paid (8,250,000), 30% now. Online at 25% is 3,750,000, at 30% 3,500,000.
        self.register_with_snapshot(self.in_person, 8_250_000, 30)
        self.assertEqual(self.quote(self.online).json()['refund_amount'], 8_250_000 - 3_750_000)

    def test_an_upgrade_pays_by_the_smaller_discount(self):
        # Paid online at 25% (3,750,000), code now 30%: in-person costs 8,250,000 (25%), not 7,700,000 (30%).
        self.register_with_snapshot(self.online, 3_750_000, 30)
        self.assertEqual(self.quote(self.in_person).json()['amount_due'], 8_250_000 - 3_750_000)

    def test_a_near_full_price_payment_upgrades_near_full_price(self):
        # Order 6352: daneshjoo, now 30%, but 4,999,001 was paid for online.
        self.register_with_snapshot(self.online, 4_999_001, 30)
        self.assertEqual(self.quote(self.in_person).json()['amount_due'], 10_997_803 - 4_999_001)

    def test_more_paid_than_the_plan_costs_never_prices_above_full(self):
        # Order 5247: paid in-person at 25% (8,250,000), then moved to online by hand.
        self.register_with_snapshot(self.online, 8_250_000, 25)
        self.assertEqual(self.quote(self.in_person).json()['amount_due'], 11_000_000 - 8_250_000)


class ProtectedDiscountTests(ModeChangeTest):
    def test_a_used_code_cannot_be_deleted(self):
        from django.db.models import ProtectedError

        discount = make_discount(self.event, percentage=20)
        self.register_paid(self.online, discount)
        with self.assertRaises(ProtectedError):
            discount.delete()
        self.assertTrue(PaymentRequest.objects.exists())


class ReUpgradeTests(ModeChangeTest):
    def test_no_upgrade_after_a_downgrade(self):
        ParticipationPlan.objects.filter(pk=self.online.pk).update(allow_mode_upgrade=True)
        self.register_paid(self.in_person)
        self.change(self.online, **REFUND)

        response = self.quote(self.in_person)

        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.error_codes(response), ['upgrade_after_downgrade'])

    def test_a_downgrade_after_an_upgrade_is_allowed(self):
        self.register_paid(self.online)
        self.verify(self.change(self.in_person).json()['change']['id'])
        self.assertEqual(self.change(self.online, **REFUND).status_code, 201)

    def test_a_failed_downgrade_does_not_count(self):
        registration = self.register_paid(self.in_person)
        ModeChange.objects.create(
            participant=self.participant, participation=registration, event=self.event, from_plan=self.in_person,
            to_plan=self.online, kind=ModeChange.Kind.DOWNGRADE, status=ModeChange.Status.FAILED,
            original_mode_paid=0, mode_amount=0,
        )
        registration.plan = self.online
        registration.save()
        self.assertEqual(self.quote(self.in_person).status_code, 200)


class FailureTests(ModeChangeTest):
    def test_the_payment_service_failing_leaves_nothing_behind(self):
        registration = self.register_paid(self.online)
        self.gateway.create_transaction.side_effect = UpstreamError()
        # 5xx responses are reported through got_request_exception, which the test client would re-raise.
        self.client.raise_request_exception = False

        response = self.change(self.in_person)

        self.assertEqual(response.status_code, 502)
        self.assertFalse(ModeChange.objects.exists())
        self.assertEqual(self.plan_of(registration), self.online)

    def test_the_bank_answering_late_is_a_409(self):
        self.register_paid(self.online)
        change_id = self.change(self.in_person).json()['change']['id']
        response = self.verify(change_id, TransactionStatus.INITIATED)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(ModeChange.objects.get().status, ModeChange.Status.PENDING)

    def test_a_registration_deleted_while_paying_needs_an_organiser(self):
        registration = self.register_paid(self.online)
        change_id = self.change(self.in_person).json()['change']['id']
        registration.delete()

        response = self.verify(change_id)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['status'], 'review')

    def test_someone_elses_change_is_a_404(self):
        self.register_paid(self.online)
        change_id = self.change(self.in_person).json()['change']['id']
        self.authenticate(make_participant())
        self.assertEqual(self.verify(change_id).status_code, 404)

    def test_a_workshop_registration_alone_cannot_change(self):
        register(self.participant, make_workshop_plan(self.event))
        self.assertEqual(self.error_codes(self.quote(self.in_person)), ['not_registered'])


class LicenceTests(ModeChangeTest):
    def setUp(self):
        super().setUp()
        self.course = SpotPlayerCourse.objects.create(course_id='c1', course_name='Recordings')
        ParticipationPlan.objects.filter(pk=self.online.pk).update(spotplayer_course=self.course)
        self.online.refresh_from_db()
        self.licence = SpotPlayerLicense.objects.create(license_id='l', license_key='k', license_url='u')

    def test_moving_to_a_plan_with_a_course_issues_its_licence(self):
        registration = self.register_paid(self.in_person)
        with mock.patch('payment.mode_changes._issue_license', return_value=self.licence) as issue:
            self.change(self.online, **REFUND)
        issue.assert_called_once()
        self.assertEqual(issue.call_args.args[1], [self.course])
        registration.refresh_from_db()
        self.assertEqual(registration.spotplayer_license, self.licence)

    def test_an_existing_licence_is_kept(self):
        registration = self.register_paid(self.in_person)
        Participation.objects.filter(pk=registration.pk).update(spotplayer_license=self.licence)
        with mock.patch('payment.mode_changes._issue_license') as issue:
            self.change(self.online, **REFUND)
        issue.assert_not_called()


@override_settings(STORAGES=IN_MEMORY_STORAGE)  # The admin's CSS: no collectstatic manifest in tests.
class AdminPageTests(ModeChangeTest):
    def setUp(self):
        super().setUp()
        self.register_paid(self.in_person)
        self.change(self.online, **REFUND)
        self.change_ = ModeChange.objects.get()
        self.client.force_login(User.objects.create_superuser('admin', 'admin@example.com', 'pw'))

    def test_the_pages_render(self):
        for url in ('/admin/payment/modechange/', f'/admin/payment/modechange/{self.change_.pk}/change/',
                    '/admin/payment/modechange/?refund=owed', '/admin/participant/participationplan/'):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_the_action_asks_first_and_shows_where_to_send_the_money(self):
        response = self.client.post(
            '/admin/payment/modechange/', {'action': 'mark_refund_paid', '_selected_action': [self.change_.pk]}
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'IR820540102680020817909002')
        self.change_.refresh_from_db()
        self.assertIsNone(self.change_.refunded_at)

    def test_the_change_page_cannot_edit_the_amounts(self):
        url = f'/admin/payment/modechange/{self.change_.pk}/change/'
        self.client.post(url, {'refund_amount': 1, 'refund_reference': 'TX', 'refund_card_number': '4111111111111111',
                               'refund_iban': 'IR820540102680020817909002', 'refund_account_holder': 'Ada'})
        self.change_.refresh_from_db()
        self.assertEqual(self.change_.refund_amount, 1_000_000)


class ConcurrencyTests(TransactionTestCase):
    """Two downgrades sent at the same moment: the registration's row lock lets exactly one through."""

    def test_two_simultaneous_downgrades_apply_once(self):
        event = make_upcoming_event()
        online = make_mode_plan(event, price=2_000_000, name='Online')
        in_person = make_mode_plan(event, price=3_000_000, name='In Person', allow_mode_downgrade=True)
        participant = make_participant()
        payment = PaymentRequest.objects.create(participant=participant, mode_paid=3_000_000)
        payment.plans.set([in_person])
        payment.set_status(PaymentStatus.PAID)
        register(participant, in_person)

        barrier = threading.Barrier(2)
        outcomes = []

        def downgrade():
            try:
                barrier.wait()
                request_mode_change(
                    participant, event.pk, online,
                    refund=RefundDetails('4111111111111111', 'IR820540102680020817909002', 'Ada'),
                )
                outcomes.append('applied')
            except Exception as error:  # The loser sees the registration already on the online plan.
                outcomes.append(type(error).__name__)
            finally:
                close_old_connections()
                connection.close()

        threads = [threading.Thread(target=downgrade) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        self.assertEqual(sorted(outcomes), ['ValidationError', 'applied'])
        self.assertEqual(ModeChange.objects.count(), 1)
        self.assertEqual(Participation.objects.get().plan, online)


class SnapshotCommandTests(ModeChangeTest):
    def setUp(self):
        super().setUp()
        self.paid = self.register_paid(self.online, make_discount(self.event, percentage=20))
        self.payment = PaymentRequest.objects.get()
        # An order from before checkout recorded prices.
        PaymentRequest.objects.filter(pk=self.payment.pk).update(order_id='order-9', mode_paid=None)

    def run_command(self, *args, amount=1_600_000, **gateway):
        with mock.patch('payment.management.commands.snapshot_payment_prices.PaymentGateway') as client:
            client.return_value.paid_amount.return_value = amount
            for name, value in gateway.items():
                setattr(client.return_value.paid_amount, name, value)
            call_command('snapshot_payment_prices', '--event', str(self.event.pk), *args, stdout=io.StringIO())

    def mode_paid(self):
        self.payment.refresh_from_db()
        return self.payment.mode_paid

    def test_records_the_split_when_the_bank_agrees(self):
        self.run_command()
        self.assertEqual(self.mode_paid(), 1_600_000)

    def test_a_full_price_add_on_keeps_its_price(self):
        # Like production order 5402: a code edited from 25% to 30% after payment, with lunch bought at full price.
        lunch = make_addon(self.online, price=5_800_000, discountable=False)
        PaymentRequestAddon.objects.create(payment=self.payment, addon=lunch, quantity=1)
        self.run_command(amount=1_500_000 + 5_800_000)  # 25% off online then; today's 20% would say 1,600,000.
        self.assertEqual(self.mode_paid(), 1_500_000)
        self.assertEqual(self.payment.addon_lines.get().paid, 5_800_000)

    def test_rescales_to_what_the_bank_charged(self):
        self.run_command(amount=1_200_000)  # The online price was lower when they paid.
        self.assertEqual(self.mode_paid(), 1_200_000)

    def test_dry_run_changes_nothing(self):
        self.run_command('--dry-run')
        self.assertIsNone(self.mode_paid())

    def test_never_overwrites_a_snapshot(self):
        PaymentRequest.objects.filter(pk=self.payment.pk).update(mode_paid=999)
        self.run_command()
        self.assertEqual(self.mode_paid(), 999)

    def test_a_free_order_is_recorded_as_free(self):
        PaymentRequest.objects.filter(pk=self.payment.pk).update(order_id='')
        self.run_command()
        self.assertEqual(self.mode_paid(), 0)

    def test_an_unreachable_payment_service_leaves_it_for_the_next_run(self):
        with self.assertRaises(CommandError):
            self.run_command(side_effect=UpstreamError())
        self.assertIsNone(self.mode_paid())
