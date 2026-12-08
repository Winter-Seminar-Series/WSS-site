import datetime
from zoneinfo import ZoneInfo

from django.db import models
from django.db.models import Prefetch, Q
from django.utils import timezone

from core.models import Speaker, SubEvent, WorkshopSession
from participant.models import ParticipationPlan

# Sub-event and workshop-session dates and times are wall-clock times in Tehran.
EVENT_TIMEZONE = ZoneInfo('Asia/Tehran')


class SkyroomRoom(models.Model):
    room_id = models.IntegerField(unique=True)
    name = models.CharField(max_length=100)
    title = models.CharField(max_length=100)

    def __str__(self):
        return self.title


class SkyroomEventQuerySet(models.QuerySet):
    def for_user(self, user, event_id: int | None = None) -> 'SkyroomEventQuerySet':
        """Streams the account has a paid plan for, optionally only through plans of one edition."""
        paid = Q(plans__participation__participant__user=user)
        if event_id is not None:
            # One filter() call, so the plan that was paid for is the plan of that edition.
            paid &= Q(plans__event_id=event_id)
        return self.filter(paid).distinct()

    def with_sessions(self) -> 'SkyroomEventQuerySet':
        """Loads everything the title, description, speakers and times are read from, in a constant number of
        queries."""
        return self.select_related(
            'room',
            'sub_event__seminar__speaker__current_organization',
            'sub_event__labtalk__speaker__current_organization',
            'sub_event__postersession__speaker__current_organization',
            'sub_event__roundtable',
            'workshop_session__workshop',
            'workshop_session__speaker__current_organization',
        ).prefetch_related(
            Prefetch(
                'sub_event__roundtable__speakers',
                queryset=Speaker.objects.select_related('current_organization').order_by('id'),
            ),
        )


class SkyroomEvent(models.Model):
    """The live stream of one session (a sub-event or a workshop session) in a Skyroom room. Its title, description
    and times are always read from that session, so editing the session updates the stream. The room can be joined
    from `start_tolerance` before the session starts until `end_tolerance` after it ends."""

    KIND_WORKSHOP_SESSION = 'workshop'
    SUB_EVENT_KINDS = {
        'S': 'seminar',
        'W': 'workshop',
        'R': 'round_table',
        'L': 'lab_talk',
        'P': 'poster_session',
    }

    room = models.ForeignKey(SkyroomRoom, on_delete=models.CASCADE)
    plans = models.ManyToManyField(
        ParticipationPlan,
        help_text='Who may join: participants registered in any of these plans.',
    )
    sub_event = models.OneToOneField(
        SubEvent,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='stream',
        help_text='The seminar, round table, lab talk or poster session streamed. Set this or a workshop session.',
    )
    workshop_session = models.OneToOneField(
        WorkshopSession,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='stream',
        help_text='The workshop session streamed. Set this or a sub-event.',
    )
    start_tolerance = models.DurationField(
        default=datetime.timedelta(minutes=15),
        help_text='How long before the session starts the room opens (hh:mm:ss).',
    )
    end_tolerance = models.DurationField(
        default=datetime.timedelta(minutes=30),
        help_text='How long after the session ends the room stays open (hh:mm:ss).',
    )

    objects = SkyroomEventQuerySet.as_manager()

    class Meta:
        constraints = [
            models.CheckConstraint(
                check=(
                    Q(sub_event__isnull=False, workshop_session__isnull=True)
                    | Q(sub_event__isnull=True, workshop_session__isnull=False)
                ),
                name='skyroom_skyroomevent_one_session',
            ),
            models.CheckConstraint(
                check=Q(start_tolerance__gte=datetime.timedelta(0), end_tolerance__gte=datetime.timedelta(0)),
                name='skyroom_skyroomevent_tolerances_not_negative',
            ),
        ]

    def __str__(self):
        return self.title

    @property
    def session(self) -> SubEvent | WorkshopSession:
        return self.sub_event or self.workshop_session

    @property
    def kind(self) -> str:
        if self.sub_event is not None:
            return self.SUB_EVENT_KINDS.get(self.sub_event.kind, 'seminar')
        return self.KIND_WORKSHOP_SESSION

    @property
    def title(self) -> str:
        if self.sub_event is not None:
            return self.sub_event.name
        session = self.workshop_session
        return f'{session.workshop.name}: {session.name}' if session.name != session.workshop.name else session.name

    @property
    def description(self) -> str:
        return self.session.description

    @property
    def speakers(self) -> list[Speaker]:
        if self.workshop_session is not None:
            return [self.workshop_session.speaker]
        sub_event = self.sub_event
        for relation in ('seminar', 'labtalk', 'postersession'):
            talk = getattr(sub_event, relation, None)
            if talk is not None:
                return [talk.speaker] if talk.speaker is not None else []
        round_table = getattr(sub_event, 'roundtable', None)
        return list(round_table.speakers.all()) if round_table is not None else []

    @property
    def starts_at(self) -> datetime.datetime:
        session = self.session
        return datetime.datetime.combine(session.date, session.starting_time, tzinfo=EVENT_TIMEZONE)

    @property
    def ends_at(self) -> datetime.datetime:
        session = self.session
        ends_at = datetime.datetime.combine(session.date, session.ending_time, tzinfo=EVENT_TIMEZONE)
        # A session that runs past midnight ends on the next day.
        return ends_at if ends_at > self.starts_at else ends_at + datetime.timedelta(days=1)

    @property
    def opens_at(self) -> datetime.datetime:
        return self.starts_at - self.start_tolerance

    @property
    def closes_at(self) -> datetime.datetime:
        return self.ends_at + self.end_tolerance

    def is_open(self, now: datetime.datetime | None = None) -> bool:
        now = now or timezone.now()
        return self.opens_at <= now <= self.closes_at
