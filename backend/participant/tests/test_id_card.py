import datetime

from common.testing import APITest, make_event, make_mode_plan, make_participant, register
from participant.models import Participation


class IDCardTests(APITest):
    def setUp(self):
        super().setUp()
        self.event = make_event()
        self.event.starting_date = datetime.date(2026, 12, 17)
        self.event.save(update_fields=['starting_date'])
        self.in_person = make_mode_plan(self.event, name='In Person')
        self.online = make_mode_plan(self.event, name='Online')
        self.participant = make_participant(first_name='Fatemeh', last_name='Rajabi')
        self.authenticate(self.participant)

    def get(self, event_id=None):
        return self.client.get(f'/api/id-card/{event_id or self.event.pk}/')

    def expected_id(self, participation: Participation) -> str:
        return f'p2026{participation.pk:04d}'

    def test_in_person_participants_get_their_id_and_name(self):
        participation = register(self.participant, self.in_person)

        response = self.get()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {'participant_id': self.expected_id(participation), 'first_name': 'Fatemeh', 'last_name': 'Rajabi'},
        )
        self.assertIn('no-cache', response.headers['Cache-Control'])

    def test_the_number_is_padded_to_four_digits(self):
        Participation.objects.create(id=7, participant=self.participant, plan=self.in_person, info=self.participant.info)

        self.assertEqual(self.get().json()['participant_id'], 'p20260007')

    def test_any_in_person_mode_counts(self):
        register(self.participant, make_mode_plan(self.event, name='In person (student)'))
        self.assertEqual(self.get().status_code, 200)

    def test_online_participants_have_no_card(self):
        register(self.participant, self.online)

        response = self.get()

        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.error_codes(response), ['no_in_person_registration'])

    def test_unregistered_users_have_no_card(self):
        response = self.get()
        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.error_codes(response), ['no_in_person_registration'])

    def test_registrations_in_another_edition_do_not_count(self):
        register(self.participant, make_mode_plan(make_event(order=11), name='In Person'))
        self.assertEqual(self.get().status_code, 404)

    def test_the_id_survives_a_change_to_in_person(self):
        # A mode change moves the same row to the new plan (payment.mode_changes).
        participation = register(self.participant, self.online)
        participation.plan = self.in_person
        participation.save(update_fields=['plan'])

        self.assertEqual(self.get().json()['participant_id'], self.expected_id(participation))

    def test_a_duplicate_registration_keeps_the_first_id(self):
        first = register(self.participant, self.in_person)
        register(self.participant, self.in_person)

        self.assertEqual(self.get().json()['participant_id'], self.expected_id(first))

    def test_uses_the_name_registered_with(self):
        register(self.participant, self.in_person)
        self.participant.info.first_name = 'Changed'
        self.participant.info.save(update_fields=['first_name'])
        # register() points the participation at the live profile; snapshot it as checkout does.
        snapshot = type(self.participant.info).objects.create(first_name='Fatemeh', last_name='Rajabi')
        Participation.objects.filter(participant=self.participant).update(info=snapshot)

        self.assertEqual(self.get().json()['first_name'], 'Fatemeh')

    def test_falls_back_to_the_profile_without_a_snapshot(self):
        participation = register(self.participant, self.in_person)
        Participation.objects.filter(pk=participation.pk).update(info=None)

        self.assertEqual(self.get().json()['last_name'], 'Rajabi')

    def test_other_users_registrations_are_not_shown(self):
        register(make_participant(), self.in_person)
        self.assertEqual(self.get().status_code, 404)

    def test_requires_sign_in(self):
        self.client.credentials()
        self.assertEqual(self.get().status_code, 401)

    def test_unknown_editions_are_not_found(self):
        self.assertEqual(self.get(event_id=999999).status_code, 404)
