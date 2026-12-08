from django.utils import timezone
from rest_framework import generics
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from participant.services import get_participant
from skyroom.client import SkyroomClient
from skyroom.models import SkyroomEvent
from skyroom.serializers import SkyroomEventSerializer, SkyroomEventWithLinkSerializer, StreamSerializer


def by_start(streams) -> list[SkyroomEvent]:
    return sorted(streams, key=lambda stream: (stream.starts_at, stream.pk))


class SkyroomEventsView(generics.GenericAPIView):
    """The signed-in participant's sessions that are open right now, in every edition. Deprecated: the frontend
    now reads `StreamsView`; remove this once that frontend is deployed."""

    serializer_class = SkyroomEventSerializer

    def get(self, request, *args, **kwargs):
        streams = SkyroomEvent.objects.for_user(request.user).with_sessions().prefetch_related('plans')
        now = timezone.now()
        return Response(self.get_serializer(by_start(s for s in streams if s.is_open(now)), many=True).data)


class StreamsView(generics.GenericAPIView):
    """Every stream of one edition the signed-in participant has paid for, open or not, in start order."""

    serializer_class = StreamSerializer

    def get(self, request, event_id: int, *args, **kwargs):
        streams = SkyroomEvent.objects.for_user(request.user, event_id).with_sessions()
        return Response(self.get_serializer(by_start(streams), many=True).data)


class SkyroomEventLinkView(generics.GenericAPIView):
    """A personal login link to one of the participant's streams: 404 for a stream they have not paid for, 403 outside
    its window (`stream_not_open` before, `stream_closed` after)."""

    serializer_class = SkyroomEventWithLinkSerializer

    def get_queryset(self):
        return SkyroomEvent.objects.for_user(self.request.user).with_sessions()

    def get(self, request, *args, **kwargs):
        event = self.get_object()
        now = timezone.now()
        if now < event.opens_at:
            raise PermissionDenied('This session is not open yet.', code='stream_not_open')
        if now > event.closes_at:
            raise PermissionDenied('This session has ended.', code='stream_closed')

        participant = get_participant(request.user)
        info = participant.info
        nickname = f'{info.first_name} {info.last_name}'.strip() if info else ''
        link = SkyroomClient().login_url(
            event.room.room_id, user_id=participant.pk, nickname=nickname or participant.user.email
        )
        return Response(self.get_serializer({'id': event.id, 'link': link}).data)
