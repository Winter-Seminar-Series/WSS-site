from django.db.models import Prefetch, QuerySet
from django.shortcuts import get_object_or_404
from django.http import Http404
from rest_framework import generics, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from core.models import (
    Event,
    LabLoungeBrochure,
    LabTalk,
    PosterSession,
    PosterSessionImage,
    RoundTable,
    Seminar,
    Speaker,
)
from core.serializers import (
    EventSerializer,
    LabLoungeBrochureSerializer,
    PosterSerializer,
    PosterSessionImageSerializer,
    PosterBallotSerializer,
    PosterRankingSerializer,
    RoundTableSerializer,
    SingleSpeakerSessionSerializer,
    SpeakerSerializer,
    career_prefetch,
)
from core.services import (
    accepted_posters,
    create_lab_brochure,
    create_poster_submission,
    ensure_registered,
    get_poster_ballot,
    poster_ranking,
    poster_submission_event,
    save_poster_ballot,
)

# --- Public content (read by the frontend at build/ISR time; one query per list) -----------------------------------


class EventListView(generics.ListAPIView):
    permission_classes = [AllowAny]
    queryset = Event.objects.order_by('order')
    serializer_class = EventSerializer


class SpeakerDetailView(generics.RetrieveAPIView):
    permission_classes = [AllowAny]
    queryset = Speaker.objects.select_related('current_organization').prefetch_related(career_prefetch())
    serializer_class = SpeakerSerializer


class EditionSessionListView(generics.ListAPIView):
    """Sessions of one edition (`<event_id>`), in schedule order."""

    permission_classes = [AllowAny]
    model: type[Seminar | LabTalk | PosterSession | RoundTable]

    def get_queryset(self) -> QuerySet:
        return (
            self.model.objects.filter(sub_event__event_id=self.kwargs['event_id'])
            .select_related('sub_event')
            .order_by('sub_event__date', 'sub_event__starting_time', 'sub_event_id')
        )


class SingleSpeakerSessionListView(EditionSessionListView):
    serializer_class = SingleSpeakerSessionSerializer

    def get_queryset(self) -> QuerySet:
        return (
            super()
            .get_queryset()
            .select_related('speaker__current_organization')
            .prefetch_related(career_prefetch('speaker'))
        )


class SeminarListView(SingleSpeakerSessionListView):
    model = Seminar


class LabTalkListView(SingleSpeakerSessionListView):
    model = LabTalk


class PosterSessionListView(SingleSpeakerSessionListView):
    model = PosterSession


class RoundTableListView(EditionSessionListView):
    model = RoundTable
    serializer_class = RoundTableSerializer

    def get_queryset(self) -> QuerySet:
        speakers = Speaker.objects.select_related('current_organization')
        return (
            super()
            .get_queryset()
            .prefetch_related(Prefetch('speakers', queryset=speakers), career_prefetch('speakers'))
        )


# --- The signed-in participant's poster submission -----------------------------------------------------------------


class PosterSessionImageView(generics.RetrieveUpdateDestroyAPIView):
    """The signed-in user's poster for one edition: GET, PUT/PATCH to replace, DELETE to withdraw."""

    serializer_class = PosterSessionImageSerializer

    def get_object(self) -> PosterSessionImage:
        event = poster_submission_event(self.kwargs.get('event_id'))
        try:
            submission = PosterSessionImage.objects.get(user=self.request.user, event=event)
        except PosterSessionImage.DoesNotExist:
            raise Http404('No poster has been submitted yet.')
        self.check_object_permissions(self.request, submission)
        return submission


class PosterSessionImageCreateView(generics.CreateAPIView):
    serializer_class = PosterSessionImageSerializer

    def perform_create(self, serializer):
        serializer.instance = create_poster_submission(
            user=self.request.user,
            event=poster_submission_event(self.kwargs.get('event_id')),
            image=serializer.validated_data['image'],
            title=serializer.validated_data.get('title', ''),
        )


# --- Visitors' choice: voting for the best posters -----------------------------------------------------------------


class AcceptedPosterListView(generics.ListAPIView):
    """The edition's accepted posters, for participants registered in it (403 `not_registered` otherwise)."""

    serializer_class = PosterSerializer

    def get_queryset(self) -> QuerySet[PosterSessionImage]:
        event = get_object_or_404(Event, pk=self.kwargs['event_id'])
        ensure_registered(self.request.user, event)
        return accepted_posters(event)


class PosterBallotView(APIView):
    """The signed-in participant's votes in one edition: `{posters, updated_at, can_vote, max_votes, voting_opens_at,
    voting_closes_at}`. GET reads it; PUT `{posters: [id, …]}` replaces every vote with one for each of up to three
    distinct accepted posters (an empty list withdraws them all). Both need a registration in the edition (403
    `not_registered`). Writes also need an in-person registration (403 `not_in_person`) and the edition's voting window
    (403 `poster_voting_not_open` / `poster_voting_closed`); 400 `invalid_poster` / `own_poster` / `duplicate_poster` /
    `too_many_posters` on the posters.
    """

    def get(self, request, event_id: int):
        ballot = get_poster_ballot(request.user, get_object_or_404(Event, pk=event_id))
        return Response(PosterBallotSerializer(ballot).data)

    def put(self, request, event_id: int):
        serializer = PosterBallotSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ballot = save_poster_ballot(
            user=request.user,
            event=get_object_or_404(Event, pk=event_id),
            poster_ids=serializer.validated_data['posters'],
        )
        return Response(PosterBallotSerializer(ballot).data)


class PosterRankingView(generics.GenericAPIView):
    """The edition's top posters: `{judges, visitors}`, each a list best first (the judges' top 3, and the visitors'
    top 3 places, where ties share a place). Public from the moment voting closes (`poster_voting_closes_at`): 403
    `poster_ranking_not_published` before that."""

    permission_classes = [AllowAny]
    serializer_class = PosterRankingSerializer

    def get(self, request, event_id: int):
        ranking = poster_ranking(get_object_or_404(Event, pk=event_id))
        return Response(self.get_serializer(ranking).data)


# --- The signed-in participant's Lab Lounge brochure ---------------------------------------------------------------


class LabLoungeBrochureView(generics.RetrieveUpdateDestroyAPIView):
    """The signed-in user's lab brochure for one edition: GET, PUT/PATCH to replace, DELETE to withdraw."""

    serializer_class = LabLoungeBrochureSerializer

    def get_object(self) -> LabLoungeBrochure:
        event = get_object_or_404(Event, pk=self.kwargs['event_id'])
        try:
            brochure = LabLoungeBrochure.objects.get(user=self.request.user, event=event)
        except LabLoungeBrochure.DoesNotExist:
            raise Http404('No brochure has been submitted yet.')
        self.check_object_permissions(self.request, brochure)
        return brochure


class LabLoungeBrochureCreateView(generics.CreateAPIView):
    serializer_class = LabLoungeBrochureSerializer

    def perform_create(self, serializer):
        serializer.instance = create_lab_brochure(
            user=self.request.user,
            event=get_object_or_404(Event, pk=self.kwargs['event_id']),
            **serializer.validated_data,
        )
