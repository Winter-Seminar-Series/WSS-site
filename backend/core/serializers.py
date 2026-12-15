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
from core.services import POSTER_VOTES_PER_VOTER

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
    # Optional, so a client that sends only the file keeps working. A replacement without it keeps the old title.
    title = serializers.CharField(max_length=300, required=False, allow_blank=True, trim_whitespace=True)

    class Meta:
        model = PosterSessionImage
        fields = ('image', 'title')

    def validate_image(self, file):
        return validate_pdf(file, max_size=self.MAX_SIZE, label='poster')


def author_name(poster: PosterSessionImage) -> str:
    # Querysets load `user__participant__info`. An account without a participant or a profile has no name to show.
    participant = getattr(poster.user, 'participant', None)
    info = participant.info if participant else None
    return f'{info.first_name} {info.last_name}'.strip() if info else ''


class PosterSerializer(serializers.ModelSerializer):
    """An accepted poster as visitors see it before voting. `image` is a signed, expiring URL."""

    author_name = serializers.SerializerMethodField()

    class Meta:
        model = PosterSessionImage
        fields = ('id', 'title', 'author_name', 'image')

    def get_author_name(self, poster) -> str:
        return author_name(poster)


class RankedPosterSerializer(serializers.ModelSerializer):
    """A poster placed by the visitors' votes. Public and cached by the frontend, so it carries no file URL (those are signed and expire)."""

    author_name = serializers.SerializerMethodField()
    rank = serializers.IntegerField()
    vote_count = serializers.IntegerField()

    class Meta:
        model = PosterSessionImage
        fields = ('id', 'rank', 'vote_count', 'title', 'author_name')

    def get_author_name(self, poster) -> str:
        return author_name(poster)


class JudgeRankedPosterSerializer(serializers.ModelSerializer):
    """A poster the judges placed. No file URL, for the same reason as `RankedPosterSerializer`."""

    author_name = serializers.SerializerMethodField()
    rank = serializers.IntegerField(source='judge_rank')

    class Meta:
        model = PosterSessionImage
        fields = ('id', 'rank', 'title', 'author_name')

    def get_author_name(self, poster) -> str:
        return author_name(poster)


class PosterRankingSerializer(serializers.Serializer):
    judges = JudgeRankedPosterSerializer(many=True)
    visitors = RankedPosterSerializer(many=True)


class PosterBallotSerializer(serializers.Serializer):
    """The signed-in participant's votes in one edition. A PUT sends only `posters`, which replaces every vote."""

    # Checked against the edition's accepted posters by core.services.save_poster_ballot.
    posters = serializers.ListField(child=serializers.IntegerField(min_value=1), allow_empty=True)
    updated_at = serializers.DateTimeField(read_only=True, allow_null=True)
    can_vote = serializers.BooleanField(read_only=True)
    max_votes = serializers.IntegerField(read_only=True)
    voting_opens_at = serializers.DateTimeField(read_only=True, allow_null=True)
    voting_closes_at = serializers.DateTimeField(read_only=True, allow_null=True)

    def validate_posters(self, posters: list[int]) -> list[int]:
        if len(set(posters)) != len(posters):
            raise serializers.ValidationError('Vote for each poster only once.', code='duplicate_poster')
        if len(posters) > POSTER_VOTES_PER_VOTER:
            raise serializers.ValidationError(
                f'Vote for at most {POSTER_VOTES_PER_VOTER} posters.', code='too_many_posters'
            )
        return posters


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
