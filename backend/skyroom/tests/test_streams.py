import datetime
from unittest import mock

from django.contrib.admin.sites import site
from django.db import IntegrityError, transaction
from django.test import RequestFactory
from django.utils import timezone

from common.testing import (
    APITest,
    make_event,
    make_mode_plan,
    make_participant,
    make_seminar,
    make_speaker,
    make_workshop_plan,
    register,
)
from core.models import Organization, RoundTable, SubEvent, WorkshopSession
from skyroom.admin import SkyroomEventForm
from skyroom.models import EVENT_TIMEZONE, SkyroomEvent, SkyroomRoom


def tehran(moment: datetime.datetime) -> datetime.datetime:
    return timezone.localtime(moment, EVENT_TIMEZONE)


class StreamTestCase(APITest):
    def setUp(self):
        super().setUp()
        self.event = make_event()
        self.plan = make_mode_plan(self.event)
        self.room = SkyroomRoom.objects.create(room_id=42, name='hall', title='Main hall')
        self.participant = make_participant()
        self.authenticate(self.participant)

    def seminar_starting_in(self, delta: datetime.timedelta, minutes: int = 60, **fields):
        start = tehran(timezone.now() + delta).replace(second=0, microsecond=0)
        end = start + datetime.timedelta(minutes=minutes)
        return make_seminar(
            self.event, date=start.date(), starting_time=start.time(), ending_time=end.time(), **fields
        )

    def stream(self, session, room=None, **fields) -> SkyroomEvent:
        target = {'workshop_session': session} if isinstance(session, WorkshopSession) else {'sub_event': session}
        stream = SkyroomEvent.objects.create(
            room=room or self.room,
            start_tolerance=datetime.timedelta(minutes=10),
            end_tolerance=datetime.timedelta(minutes=10),
            **target,
            **fields,
        )
        stream.plans.set([self.plan])
        return stream


class StreamModelTests(StreamTestCase):
    def test_reads_title_description_and_times_from_its_sub_event_in_tehran_time(self):
        seminar = make_seminar(
            self.event,
            name='Learning the World',
            description='About **agents**.',
            date=datetime.date(2026, 12, 17),
            starting_time=datetime.time(10, 15),
            ending_time=datetime.time(11, 15),
        )
        stream = self.stream(seminar.sub_event)

        self.assertEqual(stream.title, 'Learning the World')
        self.assertEqual(stream.description, 'About **agents**.')
        self.assertEqual(stream.kind, 'seminar')
        self.assertEqual([speaker.pk for speaker in stream.speakers], [seminar.speaker.pk])
        # 10:15 in Tehran (+03:30) is 06:45 UTC.
        self.assertEqual(stream.starts_at, datetime.datetime(2026, 12, 17, 6, 45, tzinfo=datetime.timezone.utc))
        self.assertEqual(stream.ends_at, datetime.datetime(2026, 12, 17, 7, 45, tzinfo=datetime.timezone.utc))
        self.assertEqual(stream.opens_at, datetime.datetime(2026, 12, 17, 6, 35, tzinfo=datetime.timezone.utc))
        self.assertEqual(stream.closes_at, datetime.datetime(2026, 12, 17, 7, 55, tzinfo=datetime.timezone.utc))

    def test_a_seminar_without_a_speaker_has_no_speakers(self):
        seminar = make_seminar(self.event)
        seminar.speaker = None
        seminar.save()

        stream = SkyroomEvent.objects.with_sessions().get(pk=self.stream(seminar.sub_event).pk)

        self.assertEqual(stream.speakers, [])

    def test_follows_later_edits_of_the_sub_event(self):
        seminar = make_seminar(self.event, name='Old name')
        stream = self.stream(seminar.sub_event)
        SubEvent.objects.filter(pk=seminar.sub_event.pk).update(name='New name', starting_time=datetime.time(8))

        stream = SkyroomEvent.objects.with_sessions().get(pk=stream.pk)

        self.assertEqual(stream.title, 'New name')
        self.assertEqual(tehran(stream.starts_at).time(), datetime.time(8))

    def test_a_session_past_midnight_ends_the_next_day(self):
        seminar = make_seminar(self.event, starting_time=datetime.time(23), ending_time=datetime.time(1))
        stream = self.stream(seminar.sub_event)

        self.assertEqual(stream.ends_at - stream.starts_at, datetime.timedelta(hours=2))

    def test_round_table_lists_all_its_speakers(self):
        sub_event = SubEvent.objects.create(
            event=self.event,
            kind='R',
            name='Panel',
            date=datetime.date(2026, 12, 17),
            starting_time=datetime.time(18, 30),
            ending_time=datetime.time(20, 30),
        )
        first, second = make_speaker('Ada'), make_speaker('Grace')
        RoundTable.objects.create(sub_event=sub_event).speakers.set([second, first])

        stream = SkyroomEvent.objects.with_sessions().get(pk=self.stream(sub_event).pk)

        self.assertEqual(stream.kind, 'round_table')
        self.assertEqual([speaker.name for speaker in stream.speakers], ['Ada', 'Grace'])

    def test_workshop_session_title_names_the_workshop(self):
        workshop_plan = make_workshop_plan(self.event)
        session = workshop_plan.workshop.workshopsession_set.get()

        stream = self.stream(session)

        self.assertEqual(stream.kind, 'workshop')
        self.assertEqual(stream.title, f'{workshop_plan.workshop.name}: Module 1')
        self.assertEqual(stream.speakers, [session.speaker])

    def test_streams_exactly_one_session(self):
        seminar = make_seminar(self.event)
        session = make_workshop_plan(self.event).workshop.workshopsession_set.get()
        for target in ({}, {'sub_event': seminar.sub_event, 'workshop_session': session}):
            with self.subTest(target=target), self.assertRaises(IntegrityError), transaction.atomic():
                SkyroomEvent.objects.create(room=self.room, **target)


class StreamApiTests(StreamTestCase):
    def setUp(self):
        super().setUp()
        self.live = self.stream(self.seminar_starting_in(datetime.timedelta(minutes=-5)).sub_event)
        self.later = self.stream(self.seminar_starting_in(datetime.timedelta(days=2)).sub_event)
        self.ended = self.stream(self.seminar_starting_in(datetime.timedelta(hours=-3)).sub_event)

    def test_timeline_lists_every_stream_of_the_edition_the_participant_paid_for(self):
        other_edition = make_event(order=11)
        other_plan = make_mode_plan(other_edition)
        other = self.stream(self.seminar_starting_in(datetime.timedelta(hours=1)).sub_event)
        other.plans.set([other_plan])

        self.assertEqual(self.client.get(f'/api/skyroom/{self.event.pk}/').json(), [])
        register(self.participant, self.plan)
        register(self.participant, other_plan)

        body = self.client.get(f'/api/skyroom/{self.event.pk}/').json()

        self.assertEqual([item['id'] for item in body], [self.ended.pk, self.live.pk, self.later.pk])
        item = body[1]
        self.assertEqual(item['title'], self.live.title)
        self.assertEqual(item['kind'], 'seminar')
        self.assertEqual(item['speakers'], [self.live.sub_event.seminar.speaker.name])
        speaker = self.live.sub_event.seminar.speaker
        self.assertEqual(
            item['speaker_profiles'],
            [
                {
                    'id': speaker.pk,
                    'name': speaker.name,
                    'designation': 'Professor',
                    'image': None,
                    'image_blurhash': '',
                    'current_organization': None,
                }
            ],
        )
        self.assertEqual(datetime.datetime.fromisoformat(item['opens_at'].replace('Z', '+00:00')), self.live.opens_at)

    def test_timeline_query_count_does_not_grow_with_streams(self):
        register(self.participant, self.plan)
        sub_event = SubEvent.objects.create(
            event=self.event,
            kind='R',
            name='Panel',
            date=datetime.date(2026, 12, 17),
            starting_time=datetime.time(18),
            ending_time=datetime.time(20),
        )
        organization = Organization.objects.create(name='Sharif University of Technology')
        speakers = [make_speaker(), make_speaker()]
        for speaker in speakers:
            speaker.current_organization = organization
            speaker.save()
        RoundTable.objects.create(sub_event=sub_event).speakers.set(speakers)
        self.stream(sub_event)
        self.stream(make_workshop_plan(self.event).workshop.workshopsession_set.get())

        # user lookup, streams, round-table speakers
        with self.assertNumQueries(3):
            self.client.get(f'/api/skyroom/{self.event.pk}/')

    def test_deprecated_list_keeps_its_shape_and_shows_open_streams_only(self):
        register(self.participant, self.plan)

        body = self.client.get('/api/skyroom/list/').json()

        self.assertEqual([item['id'] for item in body], [self.live.pk])
        self.assertEqual(
            set(body[0]), {'id', 'room', 'plans', 'title', 'description', 'starting_time', 'duration'}
        )
        self.assertEqual(body[0]['duration'], '01:00:00')

    def test_links_need_a_paid_plan_and_an_open_window(self):
        self.assertEqual(self.client.get(f'/api/skyroom/link/{self.live.pk}/').status_code, 404)
        register(self.participant, self.plan)

        for stream, code in ((self.later, 'stream_not_open'), (self.ended, 'stream_closed')):
            with self.subTest(code=code):
                response = self.client.get(f'/api/skyroom/link/{stream.pk}/')
                self.assertEqual(response.status_code, 403)
                self.assertEqual(self.error_codes(response), [code])

        with mock.patch('skyroom.views.SkyroomClient') as client:
            client.return_value.login_url.return_value = 'https://skyroom/login'
            response = self.client.get(f'/api/skyroom/link/{self.live.pk}/')

        self.assertEqual(response.json(), {'id': self.live.pk, 'link': 'https://skyroom/login'})
        self.assertEqual(client.return_value.login_url.call_args.kwargs['nickname'], 'Ada Lovelace')

    def test_room_opens_start_tolerance_before_the_start(self):
        register(self.participant, self.plan)
        soon = self.stream(
            self.seminar_starting_in(datetime.timedelta(minutes=20)).sub_event,
            room=SkyroomRoom.objects.create(room_id=43, name='b', title='B'),
        )
        url = f'/api/skyroom/link/{soon.pk}/'
        self.assertEqual(self.client.get(url).status_code, 403)

        soon.start_tolerance = datetime.timedelta(minutes=30)
        soon.save()
        with mock.patch('skyroom.views.SkyroomClient') as client:
            client.return_value.login_url.return_value = 'https://skyroom/login'
            self.assertEqual(self.client.get(url).status_code, 200)


class StreamAdminFormTests(StreamTestCase):
    def form(self, **data):
        fields = {
            'room': self.room.pk,
            'plans': [self.plan.pk],
            'start_tolerance': '00:15:00',
            'end_tolerance': '00:30:00',
            **data,
        }
        return SkyroomEventForm(data=fields)

    def test_accepts_a_sub_event_with_plans_of_its_edition(self):
        form = self.form(sub_event=make_seminar(self.event).sub_event.pk)
        self.assertTrue(form.is_valid(), form.errors)

    def test_needs_exactly_one_session(self):
        session = make_workshop_plan(self.event).workshop.workshopsession_set.get()
        self.assertFalse(self.form().is_valid())
        self.assertFalse(
            self.form(sub_event=make_seminar(self.event).sub_event.pk, workshop_session=session.pk).is_valid()
        )

    def test_rejects_plans_of_another_edition(self):
        other_plan = make_mode_plan(make_event(order=11))
        form = self.form(sub_event=make_seminar(self.event).sub_event.pk, plans=[other_plan.pk])
        self.assertIn('plans', form.errors)

    def test_workshop_session_takes_only_its_workshop_plans(self):
        workshop_plan = make_workshop_plan(self.event)
        session = workshop_plan.workshop.workshopsession_set.get()
        self.assertTrue(self.form(workshop_session=session.pk, plans=[workshop_plan.pk]).is_valid())
        self.assertIn('plans', self.form(workshop_session=session.pk).errors)

    def test_rejects_a_room_already_used_at_that_time(self):
        self.stream(make_seminar(self.event, starting_time=datetime.time(9), ending_time=datetime.time(10)).sub_event)
        overlapping = make_seminar(self.event, starting_time=datetime.time(9, 30), ending_time=datetime.time(10, 30))
        back_to_back = make_seminar(self.event, starting_time=datetime.time(10), ending_time=datetime.time(11))

        self.assertIn('room', self.form(sub_event=overlapping.sub_event.pk).errors)
        self.assertTrue(self.form(sub_event=back_to_back.sub_event.pk).is_valid())

    def test_editing_a_stream_does_not_clash_with_itself(self):
        stream = self.stream(make_seminar(self.event).sub_event)
        form = SkyroomEventForm(
            instance=stream,
            data={
                'sub_event': stream.sub_event.pk,
                'room': self.room.pk,
                'plans': [self.plan.pk],
                'start_tolerance': '00:20:00',
                'end_tolerance': '00:30:00',
            },
        )
        self.assertTrue(form.is_valid(), form.errors)

    def test_admin_changelist_renders(self):
        self.stream(make_seminar(self.event).sub_event)
        admin = site._registry[SkyroomEvent]
        rows = list(admin.get_queryset(RequestFactory().get('/admin/skyroom/skyroomevent/')))
        self.assertEqual(admin.starts(rows[0]), '2025-04-10 09:00')
