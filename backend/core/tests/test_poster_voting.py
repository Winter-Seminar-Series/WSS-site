import datetime
from unittest import mock

from django.db import IntegrityError, transaction
from django.test import override_settings
from django.utils import timezone

from common.testing import APITest, User, make_event, make_mode_plan, make_participant, register
from core.models import Event, PosterSessionImage, PosterVote
from core.tests.test_content import IN_MEMORY_STORAGE


HOUR = datetime.timedelta(hours=1)


def make_open_event() -> Event:
    """An edition whose poster voting is open right now."""
    now = timezone.now()
    return Event.objects.create(
        name='WSS',
        order=11,
        starting_date=now.date(),
        ending_date=now.date(),
        poster_voting_opens_at=now - HOUR,
        poster_voting_closes_at=now + HOUR,
    )


def set_window(event: Event, opens_at, closes_at) -> None:
    Event.objects.filter(pk=event.pk).update(poster_voting_opens_at=opens_at, poster_voting_closes_at=closes_at)


def close_voting(event: Event) -> None:
    now = timezone.now()
    set_window(event, now - 2 * HOUR, now - HOUR)


def make_poster(event: Event, *, accepted: bool = True, **info) -> PosterSessionImage:
    author = make_participant(**info)
    return PosterSessionImage.objects.create(
        user=author.user, event=event, image='poster-images/poster.pdf', is_accepted=accepted
    )


def make_voter(event: Event, mode: str = 'In Person'):
    voter = make_participant()
    register(voter, make_mode_plan(event, name=mode))
    return voter


@override_settings(STORAGES=IN_MEMORY_STORAGE)
class PosterVotingTests(APITest):
    def setUp(self):
        super().setUp()
        self.event = make_open_event()
        self.url = f'/api/poster-session/{self.event.pk}/ballot/'
        self.poster = make_poster(self.event)
        self.voter = make_voter(self.event)
        self.authenticate(self.voter)

    def vote(self, *posters):
        return self.client.put(self.url, {'posters': [poster.pk for poster in posters]}, format='json')

    def voted_for(self) -> set[int]:
        return set(PosterVote.objects.filter(user=self.voter.user).values_list('poster_id', flat=True))

    def test_new_submissions_are_not_accepted(self):
        field = PosterSessionImage._meta.get_field('is_accepted')
        self.assertIs(field.default, False)

    def test_an_empty_ballot_before_voting(self):
        body = self.client.get(self.url).json()
        self.assertEqual(body['posters'], [])
        self.assertIsNone(body['updated_at'])
        self.assertIs(body['can_vote'], True)
        self.assertEqual(body['max_votes'], 3)
        self.assertIsNotNone(body['voting_closes_at'])

    def test_votes_for_up_to_three_posters(self):
        second, third = make_poster(self.event), make_poster(self.event)

        response = self.vote(self.poster, second, third)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['posters'], [self.poster.pk, second.pk, third.pk])
        self.assertEqual(self.client.get(self.url).json()['posters'], [self.poster.pk, second.pk, third.pk])
        self.assertEqual(self.voted_for(), {self.poster.pk, second.pk, third.pk})

    def test_a_new_ballot_replaces_the_old_one(self):
        second, third = make_poster(self.event), make_poster(self.event)
        self.vote(self.poster, second)
        kept = PosterVote.objects.get(user=self.voter.user, poster=second)

        self.assertEqual(self.vote(second, third).status_code, 200)

        self.assertEqual(self.voted_for(), {second.pk, third.pk})
        self.assertTrue(PosterVote.objects.filter(pk=kept.pk).exists())

    def test_an_empty_ballot_withdraws_every_vote(self):
        self.vote(self.poster)
        self.assertEqual(self.vote().status_code, 200)
        self.assertEqual(self.voted_for(), set())

    def test_rejects_more_than_three_posters(self):
        posters = [self.poster, *(make_poster(self.event) for _ in range(3))]
        response = self.vote(*posters)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.error_codes(response), ['too_many_posters'])
        self.assertFalse(PosterVote.objects.exists())

    def test_rejects_the_same_poster_twice(self):
        response = self.vote(self.poster, self.poster)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.error_codes(response), ['duplicate_poster'])

    def test_requires_sign_in(self):
        self.client.credentials()
        self.assertEqual(self.vote(self.poster).status_code, 401)

    def test_a_signed_up_account_without_registration_cannot_vote(self):
        self.authenticate(make_participant())
        for response in (self.vote(self.poster), self.client.get(self.url)):
            self.assertEqual(response.status_code, 403)
            self.assertEqual(self.error_codes(response), ['not_registered'])
        self.assertFalse(PosterVote.objects.exists())

    def test_a_registration_in_another_edition_does_not_count(self):
        outsider = make_participant()
        register(outsider, make_mode_plan(make_event(order=9), name='In Person'))
        self.authenticate(outsider)
        response = self.vote(self.poster)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.error_codes(response), ['not_registered'])
        self.assertFalse(PosterVote.objects.exists())

    def test_an_online_participant_sees_the_ballot_but_cannot_vote(self):
        self.authenticate(make_voter(self.event, mode='Online'))
        self.assertIs(self.client.get(self.url).json()['can_vote'], False)
        response = self.vote(self.poster)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.error_codes(response), ['not_in_person'])
        self.assertFalse(PosterVote.objects.exists())

    def test_rejects_unaccepted_and_other_edition_posters(self):
        unaccepted = make_poster(self.event, accepted=False)
        elsewhere = make_poster(make_event(order=9))
        for poster in (unaccepted, elsewhere):
            response = self.vote(self.poster, poster)
            self.assertEqual(response.status_code, 400)
            self.assertEqual(self.error_codes(response), ['invalid_poster'])
        self.assertFalse(PosterVote.objects.exists())

    def test_rejects_own_poster(self):
        own = PosterSessionImage.objects.create(
            user=self.voter.user, event=self.event, image='poster-images/own.pdf', is_accepted=True
        )
        response = self.vote(own)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.error_codes(response), ['own_poster'])

    def test_the_database_refuses_two_votes_for_one_poster(self):
        PosterVote.objects.create(user=self.voter.user, event=self.event, poster=self.poster)
        with self.assertRaises(IntegrityError), transaction.atomic():
            PosterVote.objects.create(user=self.voter.user, event=self.event, poster=self.poster)

    def assert_refused(self, code):
        for response in (self.vote(self.poster), self.vote()):
            self.assertEqual(response.status_code, 403)
            self.assertEqual(self.error_codes(response), [code])

    def test_closed_after_the_window(self):
        self.vote(self.poster)
        close_voting(self.event)
        self.assert_refused('poster_voting_closed')
        self.assertEqual(PosterVote.objects.count(), 1)

    def test_not_open_before_the_window(self):
        now = timezone.now()
        set_window(self.event, now + HOUR, now + 2 * HOUR)
        self.assert_refused('poster_voting_not_open')
        self.assertFalse(PosterVote.objects.exists())

    def test_not_open_without_a_window(self):
        set_window(self.event, None, None)
        self.assert_refused('poster_voting_not_open')

    def test_window_includes_its_opening_and_excludes_its_closing(self):
        now = timezone.now()
        with mock.patch('core.services.timezone.now', return_value=now):
            set_window(self.event, now, now + HOUR)
            self.assertEqual(self.vote(self.poster).status_code, 200)
            set_window(self.event, now - HOUR, now)
            self.assertEqual(self.error_codes(self.vote(self.poster)), ['poster_voting_closed'])

    def test_withdrawn_poster_takes_its_votes(self):
        self.vote(self.poster)
        self.poster.delete()
        self.assertFalse(PosterVote.objects.exists())


@override_settings(STORAGES=IN_MEMORY_STORAGE)
class AcceptedPosterListTests(APITest):
    def setUp(self):
        super().setUp()
        self.event = make_open_event()
        self.url = f'/api/poster-session/{self.event.pk}/posters/'

    def test_lists_only_accepted_posters_of_the_edition(self):
        accepted = make_poster(self.event, first_name='Grace', last_name='Hopper')
        PosterSessionImage.objects.filter(pk=accepted.pk).update(title='Compilers for Everyone')
        make_poster(self.event, accepted=False)
        make_poster(make_event(order=9))
        self.authenticate(make_voter(self.event))

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        [poster] = response.json()
        self.assertEqual(poster['id'], accepted.pk)
        self.assertEqual(poster['author_name'], 'Grace Hopper')
        self.assertEqual(poster['title'], 'Compilers for Everyone')
        self.assertTrue(poster['image'])

    def test_query_count_does_not_grow_with_the_list(self):
        self.authenticate(make_voter(self.event))
        make_poster(self.event)
        with self.assertNumQueries(4):  # user, registration check, event, posters
            self.client.get(self.url)
        make_poster(self.event)
        make_poster(self.event)
        with self.assertNumQueries(4):
            self.client.get(self.url)

    def test_requires_registration(self):
        self.authenticate(make_participant())
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.error_codes(response), ['not_registered'])


class PosterRankingTests(APITest):
    def setUp(self):
        super().setUp()
        self.event = make_open_event()
        self.url = f'/api/poster-session/{self.event.pk}/ranking/'

    def give_votes(self, poster: PosterSessionImage, count: int) -> None:
        for _ in range(count):
            PosterVote.objects.create(user=make_participant().user, event=self.event, poster=poster)

    def close_voting(self) -> None:
        close_voting(self.event)

    def test_hidden_while_voting_is_open(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.error_codes(response), ['poster_ranking_not_published'])

    def test_top_three_with_competition_ranking_for_ties(self):
        first, tied_a, tied_b, fourth, unvoted = (make_poster(self.event) for _ in range(5))
        unaccepted = make_poster(self.event, accepted=False)
        self.give_votes(first, 5)
        self.give_votes(tied_a, 3)
        self.give_votes(tied_b, 3)
        self.give_votes(fourth, 1)
        self.give_votes(unaccepted, 9)
        self.close_voting()

        response = self.client.get(self.url)  # public: no credentials

        self.assertEqual(response.status_code, 200)
        visitors = response.json()['visitors']
        self.assertEqual(
            [(item['id'], item['rank'], item['vote_count']) for item in visitors],
            [(first.pk, 1, 5), (tied_a.pk, 2, 3), (tied_b.pk, 2, 3)],
        )
        self.assertNotIn('image', visitors[0])

    def test_a_tie_for_third_lists_every_poster_tied_there(self):
        posters = [make_poster(self.event) for _ in range(4)]
        for poster, votes in zip(posters, (4, 3, 1, 1)):
            self.give_votes(poster, votes)
        self.close_voting()

        ranks = [item['rank'] for item in self.client.get(self.url).json()['visitors']]

        self.assertEqual(ranks, [1, 2, 3, 3])

    def test_empty_without_votes(self):
        make_poster(self.event)
        self.close_voting()
        self.assertEqual(self.client.get(self.url).json(), {'judges': [], 'visitors': []})

    def test_judges_and_visitors_are_ranked_independently(self):
        judges_first = make_poster(self.event, first_name='Grace', last_name='Hopper')
        judges_second = make_poster(self.event, first_name='Alan', last_name='Turing')
        crowd_favourite = make_poster(self.event)
        PosterSessionImage.objects.filter(pk=judges_first.pk).update(judge_rank=1)
        PosterSessionImage.objects.filter(pk=judges_second.pk).update(judge_rank=2)
        self.give_votes(crowd_favourite, 4)
        self.give_votes(judges_first, 1)
        self.close_voting()

        with self.assertNumQueries(3):  # event, judges' places, visitors' places
            response = self.client.get(self.url)

        body = response.json()
        self.assertEqual(
            body['judges'],
            [
                {'id': judges_first.pk, 'rank': 1, 'title': '', 'author_name': 'Grace Hopper'},
                {'id': judges_second.pk, 'rank': 2, 'title': '', 'author_name': 'Alan Turing'},
            ],
        )
        self.assertEqual([item['id'] for item in body['visitors']], [crowd_favourite.pk, judges_first.pk])

    def test_judges_ranking_is_hidden_while_voting_is_open(self):
        poster = make_poster(self.event)
        PosterSessionImage.objects.filter(pk=poster.pk).update(judge_rank=1)
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_hidden_without_a_window(self):
        set_window(self.event, None, None)
        self.assertEqual(self.error_codes(self.client.get(self.url)), ['poster_ranking_not_published'])

    def test_published_the_moment_voting_closes(self):
        now = timezone.now()
        set_window(self.event, now - HOUR, now)
        with mock.patch('core.services.timezone.now', return_value=now):
            self.assertEqual(self.client.get(self.url).status_code, 200)


class VotingWindowTests(APITest):
    def setUp(self):
        super().setUp()
        self.event = make_open_event()

    def test_window_must_be_complete_and_ordered(self):
        now = timezone.now()
        for opens_at, closes_at in ((now, None), (None, now), (now, now), (now + HOUR, now)):
            with self.subTest(opens_at=opens_at, closes_at=closes_at), self.assertRaises(IntegrityError):
                with transaction.atomic():
                    set_window(self.event, opens_at, closes_at)

    def test_the_admin_reads_the_window_in_tehran_time(self):
        admin = User.objects.create_superuser('admin', 'admin@example.com', 'pw')
        self.client.force_login(admin)
        response = self.client.post(
            f'/admin/core/event/{self.event.pk}/change/',
            {
                'name': self.event.name,
                'order': self.event.order,
                'description': '',
                'starting_date': '2026-12-20',
                'ending_date': '2026-12-22',
                'poster_voting_opens_at_0': '2026-12-21',
                'poster_voting_opens_at_1': '10:00:00',
                'poster_voting_closes_at_0': '2026-12-21',
                'poster_voting_closes_at_1': '18:30:00',
            },
        )
        self.assertEqual(response.status_code, 302)
        self.event.refresh_from_db()
        # Tehran is UTC+3:30.
        self.assertEqual(self.event.poster_voting_opens_at, datetime.datetime(2026, 12, 21, 6, 30, tzinfo=datetime.UTC))
        self.assertEqual(self.event.poster_voting_closes_at, datetime.datetime(2026, 12, 21, 15, tzinfo=datetime.UTC))

    def test_the_events_api_exposes_the_window(self):
        [event] = self.client.get('/api/event/').json()
        self.assertIn('poster_voting_opens_at', event)
        self.assertIn('poster_voting_closes_at', event)


class JudgeRankConstraintTests(APITest):
    def setUp(self):
        super().setUp()
        self.event = make_open_event()

    def place(self, poster, rank):
        with transaction.atomic():
            PosterSessionImage.objects.filter(pk=poster.pk).update(judge_rank=rank)

    def test_each_place_goes_to_one_poster_per_edition(self):
        self.place(make_poster(self.event), 1)
        with self.assertRaises(IntegrityError):
            self.place(make_poster(self.event), 1)
        # The same place in another edition is fine.
        self.place(make_poster(make_event(order=9)), 1)

    def test_only_places_one_to_three(self):
        with self.assertRaises(IntegrityError):
            self.place(make_poster(self.event), 4)

    def test_only_an_accepted_poster_can_be_placed(self):
        with self.assertRaises(IntegrityError):
            self.place(make_poster(self.event, accepted=False), 1)
