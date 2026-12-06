from common.testing import APITest, make_event, make_mode_plan, make_participant, make_workshop_plan
from participant.services import REFERRAL_CODE_ALPHABET, get_or_create_referral_code, referred_count
from payment.models import PaymentRequest, PaymentStatus


def pay(payer, plans, referrer, status=PaymentStatus.PAID) -> PaymentRequest:
    payment = PaymentRequest.objects.create(participant=payer, referrer=referrer)
    payment.plans.set(plans)
    payment.set_status(status)
    return payment


class ReferralCodeTests(APITest):
    def test_a_code_is_created_once_and_then_kept(self):
        participant = make_participant()
        code = get_or_create_referral_code(participant)

        self.assertEqual(len(code), 8)
        self.assertTrue(set(code) <= set(REFERRAL_CODE_ALPHABET))
        self.assertEqual(get_or_create_referral_code(participant), code)
        participant.refresh_from_db()
        self.assertEqual(participant.referral_code, code)

    def test_a_code_set_elsewhere_in_the_meantime_wins(self):
        # Two first requests at once: the second must not overwrite the code the first one stored.
        participant = make_participant()
        stale = type(participant).objects.get(pk=participant.pk)
        first = get_or_create_referral_code(participant)
        self.assertEqual(get_or_create_referral_code(stale), first)

    def test_codes_differ_between_participants(self):
        self.assertNotEqual(
            get_or_create_referral_code(make_participant()), get_or_create_referral_code(make_participant())
        )


class ReferredCountTests(APITest):
    def setUp(self):
        super().setUp()
        self.event = make_event()
        self.mode = make_mode_plan(self.event)
        self.workshop = make_workshop_plan(self.event)
        self.referrer = make_participant()

    def test_counts_each_paying_person_once(self):
        friend = make_participant()
        pay(friend, [self.mode], self.referrer)
        pay(friend, [self.workshop], self.referrer)
        pay(make_participant(), [self.mode], self.referrer)
        self.assertEqual(referred_count(self.referrer, self.event.pk), 2)

    def test_unpaid_payments_do_not_count(self):
        pay(make_participant(), [self.mode], self.referrer, PaymentStatus.PENDING)
        pay(make_participant(), [self.mode], self.referrer, PaymentStatus.FAILED)
        self.assertEqual(referred_count(self.referrer, self.event.pk), 0)

    def test_counts_per_edition(self):
        other = make_event(order=11)
        pay(make_participant(), [make_mode_plan(other)], self.referrer)
        self.assertEqual(referred_count(self.referrer, self.event.pk), 0)
        self.assertEqual(referred_count(self.referrer, other.pk), 1)

    def test_other_referrers_do_not_count(self):
        pay(make_participant(), [self.mode], make_participant())
        pay(make_participant(), [self.mode], None)
        self.assertEqual(referred_count(self.referrer, self.event.pk), 0)


class ReferralEndpointTests(APITest):
    def setUp(self):
        super().setUp()
        self.event = make_event()
        self.participant = make_participant()
        self.authenticate(self.participant)

    def test_returns_only_the_code_and_the_count(self):
        pay(make_participant(), [make_mode_plan(self.event)], self.participant)

        response = self.client.get(f'/api/referral/{self.event.pk}/')

        self.assertEqual(response.status_code, 200)
        self.participant.refresh_from_db()
        self.assertEqual(response.json(), {'code': self.participant.referral_code, 'referred_count': 1})
        self.assertIn('no-cache', response.headers['Cache-Control'])

    def test_requires_sign_in(self):
        self.client.credentials()
        self.assertEqual(self.client.get(f'/api/referral/{self.event.pk}/').status_code, 401)

    def test_unknown_editions_are_not_found(self):
        self.assertEqual(self.client.get('/api/referral/999999/').status_code, 404)
