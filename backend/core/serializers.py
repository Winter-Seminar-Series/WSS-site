from django.core.validators import FileExtensionValidator
from django.db.models import Prefetch
from rest_framework import serializers

from core.models import (
    CareerStep,
    Event,
    LabLoungeBrochure,
    Organization,
    PosterSessionImage,
    RoundTable,
    Speaker,
    SubEvent,
    Workshop,
    WorkshopSession,
)

# The response shapes are mirrored by the frontend (frontend/types/events.api.type.ts): add fields, never rename.


class EventSerializer(serializers.ModelSerializer):
    class Meta:
        model = Event
        fields = '__all__'


def career_prefetch(speaker_path: str = '') -> Prefetch:
    """Loads, in one query, the career that `SpeakerSerializer` renders for the speaker(s) at `speaker_path` (empty
    when the queryset is of speakers)."""
    lookup = f'{speaker_path}__career' if speaker_path else 'career'
    return Prefetch(lookup, queryset=CareerStep.objects.select_related('organization'))


class OrganizationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Organization
        fields = ('name', 'logo', 'website')


class CareerStepSerializer(serializers.ModelSerializer):
    name = serializers.CharField(source='organization.name')
    logo = serializers.ImageField(source='organization.logo')
    website = serializers.URLField(source='organization.website')

    class Meta:
        model = CareerStep
        fields = ('name', 'logo', 'website')


class SpeakerSerializer(serializers.ModelSerializer):
    # Querysets that render speakers load this with `career_prefetch`, or each speaker costs a query.
    career = CareerStepSerializer(many=True, read_only=True)
    # Querysets that render speakers `select_related` it, as they do the speaker.
    current_organization = OrganizationSerializer(read_only=True)

    class Meta:
        model = Speaker
        fields = '__all__'


class SubEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = SubEvent
        fields = '__all__'


class SingleSpeakerSessionSerializer(serializers.Serializer):
    """A seminar, lab talk or poster session: the shared sub-event plus its one speaker (`null` for a seminar whose
    speaker is not known yet)."""

    sub_event = SubEventSerializer()
    speaker = SpeakerSerializer(allow_null=True)


class RoundTableSerializer(serializers.ModelSerializer):
    sub_event = SubEventSerializer()
    speakers = SpeakerSerializer(many=True)

    class Meta:
        model = RoundTable
        fields = ('sub_event', 'speakers')


class WorkshopSessionSerializer(serializers.ModelSerializer):
    # `speaker` stays the id for existing clients; `speaker_details` saves them a request per speaker.
    speaker_details = SpeakerSerializer(source='speaker', read_only=True)

    class Meta:
        model = WorkshopSession
        fields = '__all__'


class WorkshopSerializer(serializers.ModelSerializer):
    sessions = WorkshopSessionSerializer(source='workshopsession_set', many=True)

    class Meta:
        model = Workshop
        fields = ('name', 'description', 'sessions', 'poster', 'thumbnail', 'poster_blurhash', 'thumbnail_blurhash')


def validate_pdf(file, *, max_size: int, label: str):
    if file.size > max_size:
        raise serializers.ValidationError(
            f'The {label} must be {max_size // (1024 * 1024)} MB or smaller.', code='file_too_large'
        )
    position = file.tell()
    signature = file.read(4)
    file.seek(position)
    if signature != b'%PDF':
        raise serializers.ValidationError('Choose a valid PDF file.', code='invalid_pdf')
    return file


class PosterSessionImageSerializer(serializers.ModelSerializer):
    MAX_SIZE = 10 * 1024 * 1024

    image = serializers.FileField(validators=[FileExtensionValidator(['pdf'])])

    class Meta:
        model = PosterSessionImage
        fields = ('image',)

    def validate_image(self, file):
        return validate_pdf(file, max_size=self.MAX_SIZE, label='poster')


class LabLoungeBrochureSerializer(serializers.ModelSerializer):
    MAX_SIZE = 10 * 1024 * 1024

    file = serializers.FileField(validators=[FileExtensionValidator(['pdf'])])
    lab_name = serializers.CharField(max_length=200, trim_whitespace=True)

    class Meta:
        model = LabLoungeBrochure
        fields = ('lab_name', 'file', 'updated_at')
        read_only_fields = ('updated_at',)

    def validate_file(self, file):
        return validate_pdf(file, max_size=self.MAX_SIZE, label='brochure')
