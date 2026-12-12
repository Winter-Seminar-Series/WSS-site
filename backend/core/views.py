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
    PosterVoteSerializer,
    PosterRankingSerializer,
    RoundTableSerializer,
    SingleSpeakerSessionSerializer,
    SpeakerSerializer,
    career_prefetch,
)
from core.services import (
    accepted_posters,
    cast_poster_vote,
    create_lab_brochure,
    create_poster_submission,
    ensure_registered,
    get_poster_vote,
    poster_ranking,
    poster_submission_event,
    withdraw_poster_vote,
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
        )


# --- Visitors' choice: voting for the best posters -----------------------------------------------------------------


class AcceptedPosterListView(generics.ListAPIView):
    """The edition's accepted posters, for participants registered in it (403 `not_registered` otherwise)."""

    serializer_class = PosterSerializer

    def get_queryset(self) -> QuerySet[PosterSessionImage]:
        event = get_object_or_404(Event, pk=self.kwargs['event_id'])
        ensure_registered(self.request.user, event)
        return accepted_posters(event)


class PosterVoteView(APIView):
    """The signed-in participant's vote in one edition. GET reads it (404 `poster_vote_not_found`), PUT `{poster}` casts
    or changes it (201 or 200), DELETE withdraws it. Writes are only accepted inside the edition's voting window: 403
    `poster_voting_not_open` before it (or without one) and `poster_voting_closed` after it; 403 `not_registered`
    without a registration in the edition; 400 `invalid_poster` / `own_poster` on the poster.
    """

    def get(self, request, event_id: int):
        vote = get_poster_vote(request.user, get_object_or_404(Event, pk=event_id))
        return Response(PosterVoteSerializer(vote).data)

    def put(self, request, event_id: int):
        serializer = PosterVoteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        vote, created = cast_poster_vote(
            user=request.user,
            event=get_object_or_404(Event, pk=event_id),
            poster_id=serializer.validated_data['poster_id'],
        )
        return Response(
            PosterVoteSerializer(vote).data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK
        )

    def delete(self, request, event_id: int):
        withdraw_poster_vote(request.user, get_object_or_404(Event, pk=event_id))
        return Response(status=status.HTTP_204_NO_CONTENT)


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
