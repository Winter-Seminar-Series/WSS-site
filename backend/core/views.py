from django.db.models import Prefetch, QuerySet
from django.shortcuts import get_object_or_404
from django.http import Http404
from rest_framework import generics
from rest_framework.permissions import AllowAny

from core.models import Event, LabLoungeBrochure, LabTalk, PosterSession, PosterSessionImage, RoundTable, Seminar, Speaker
from core.serializers import (
    EventSerializer,
    LabLoungeBrochureSerializer,
    PosterSessionImageSerializer,
    RoundTableSerializer,
    SingleSpeakerSessionSerializer,
    SpeakerSerializer,
    career_prefetch,
)
from core.services import create_lab_brochure, create_poster_submission, poster_submission_event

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
