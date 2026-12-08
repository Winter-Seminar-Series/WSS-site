from rest_framework import serializers

from core.models import Speaker
from core.serializers import OrganizationSerializer
from skyroom.models import SkyroomEvent, SkyroomRoom


class SkyroomRoomSerializer(serializers.ModelSerializer):
    class Meta:
        model = SkyroomRoom
        fields = ('room_id', 'name', 'title')


class SkyroomEventSerializer(serializers.ModelSerializer):
    """The shape of the old `list/` endpoint. Deprecated: remove it once the frontend reads `<event_id>/`."""

    room = SkyroomRoomSerializer()
    title = serializers.CharField()
    description = serializers.CharField()
    starting_time = serializers.DateTimeField(source='starts_at')
    duration = serializers.SerializerMethodField()

    class Meta:
        model = SkyroomEvent
        fields = ('id', 'room', 'plans', 'title', 'description', 'starting_time', 'duration')

    def get_duration(self, stream: SkyroomEvent) -> str:
        return serializers.DurationField().to_representation(stream.ends_at - stream.starts_at)


class StreamSpeakerSerializer(serializers.ModelSerializer):
    """Who presents a stream, for its card: no bio or career, which the stream page does not show."""

    current_organization = OrganizationSerializer(read_only=True)

    class Meta:
        model = Speaker
        fields = ('id', 'name', 'designation', 'image', 'image_blurhash', 'current_organization')


class StreamSerializer(serializers.ModelSerializer):
    """One session on the participant's stream timeline. `opens_at`..`closes_at` is when a link can be had."""

    title = serializers.CharField()
    description = serializers.CharField()
    kind = serializers.CharField()
    speakers = serializers.SerializerMethodField()
    speaker_profiles = StreamSpeakerSerializer(source='speakers', many=True, read_only=True)
    starts_at = serializers.DateTimeField()
    ends_at = serializers.DateTimeField()
    opens_at = serializers.DateTimeField()
    closes_at = serializers.DateTimeField()

    class Meta:
        model = SkyroomEvent
        fields = (
            'id',
            'title',
            'description',
            'kind',
            'speakers',
            'speaker_profiles',
            'starts_at',
            'ends_at',
            'opens_at',
            'closes_at',
        )

    def get_speakers(self, stream: SkyroomEvent) -> list[str]:
        return [speaker.name for speaker in stream.speakers]


class SkyroomEventWithLinkSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    link = serializers.CharField()
