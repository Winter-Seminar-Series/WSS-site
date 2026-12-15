import uuid

from django.contrib.auth.models import User
from django.db import models
from django.utils.deconstruct import deconstructible

from common.fields import WebPImageField
from common.models import BlurHashMixin, blurhash_field


@deconstructible
class UniqueUploadPath:
    """`upload_to` that stores every file under a random name, so URLs cannot be guessed or collide.

    Migrations reference it as `core.models.UniqueUploadPath`: keep it here.
    """

    def __init__(self, sub_path):
        self.sub_path = sub_path

    def __call__(self, instance, filename):
        ext = filename.split('.')[-1]
        return f"{self.sub_path}/{uuid.uuid4()}.{ext}"


def ordinal(number: int) -> str:
    if 10 <= number % 100 <= 20:
        suffix = 'th'
    else:
        suffix = {1: 'st', 2: 'nd', 3: 'rd'}.get(number % 10, 'th')
    return f'{number}{suffix}'


class Event(models.Model):
    """One edition of the series. Its id (not its order) is what the API's `<event_id>` and the frontend's edition
    registry (frontend/lib/editions.ts, `eventId`) refer to."""

    class Meta:
        unique_together = ['name', 'order']
        constraints = [
            models.CheckConstraint(
                check=(
                    models.Q(poster_voting_opens_at__isnull=True, poster_voting_closes_at__isnull=True)
                    # Spelled out: with one side NULL the comparison is NULL, which a CHECK would let through.
                    | models.Q(
                        poster_voting_opens_at__isnull=False,
                        poster_voting_closes_at__isnull=False,
                        poster_voting_opens_at__lt=models.F('poster_voting_closes_at'),
                    )
                ),
                name='poster_voting_window_complete_and_ordered',
                violation_error_message='Set both poster-voting times, with the opening before the closing, or neither.',
            ),
        ]

    name = models.TextField(max_length=50)
    order = models.IntegerField(default=1)
    description = models.TextField(max_length=5000, blank=True)
    starting_date = models.DateField()
    ending_date = models.DateField()
    # Visitors' choice voting (core.PosterVote) is open from `opens_at` (inclusive) to `closes_at` (exclusive), and its
    # ranking is published at `closes_at`. Without a window the edition has no voting.
    poster_voting_opens_at = models.DateTimeField(
        null=True, blank=True, help_text='Tehran time. When registered participants can start voting for posters.'
    )
    poster_voting_closes_at = models.DateTimeField(
        null=True, blank=True, help_text='Tehran time. When voting ends and the poster ranking is published.'
    )

    def __str__(self) -> str:
        return f'{ordinal(self.order)} {self.name}'


class SubEvent(BlurHashMixin, models.Model):
    KIND_CHOICES = (
        ('S', 'Seminar'),
        ('W', 'Workshop'),
        ('R', 'Round Table'),
        ('L', 'Lab Talk'),
        ('P', 'Poster Session')
    )

    VENUE_CHOICES = (
        ('V', 'Virtual'),
        ('P', 'Physical'),
        ('H', 'Hybrid'),
    )

    event = models.ForeignKey(Event, on_delete=models.CASCADE)
    kind = models.CharField(max_length=1, choices=KIND_CHOICES, default='S')
    name = models.TextField(max_length=200)
    description = models.TextField(max_length=5000, blank=True)
    starting_time = models.TimeField()
    ending_time = models.TimeField()
    date = models.DateField()
    venue = models.CharField(max_length=1, choices=VENUE_CHOICES, default='V')
    link = models.URLField(max_length=200, blank=True)
    poster = WebPImageField(upload_to=UniqueUploadPath('posters'), null=True, blank=True)
    thumbnail = WebPImageField(upload_to=UniqueUploadPath('thumbnails'), null=True, blank=True)

    BLURHASH_FIELDS = {'poster': 'poster_blurhash', 'thumbnail': 'thumbnail_blurhash'}
    poster_blurhash = blurhash_field()
    thumbnail_blurhash = blurhash_field()

    def __str__(self) -> str:
        return f'{self.name}'


class Speaker(BlurHashMixin, models.Model):
    name = models.TextField(max_length=50, blank=False)
    designation = models.TextField(max_length=150, blank=True)
    description = models.TextField(max_length=5000, blank=True)
    image = WebPImageField(upload_to=UniqueUploadPath('speakers'), null=True, blank=True)
    linkedin = models.URLField(max_length=200, blank=True)
    google_scholar = models.URLField(max_length=200, blank=True)
    current_organization = models.ForeignKey(
        'Organization',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='current_speakers',
        help_text='Where the speaker is now. Its logo badges their photo on the site.',
    )

    BLURHASH_FIELDS = {'image': 'image_blurhash'}
    image_blurhash = blurhash_field()

    def __str__(self) -> str:
        return f'{self.name} - {self.designation}'


class Organization(models.Model):
    """A university, lab or company. Shared by every speaker who studied or worked there, so each logo is uploaded
    once."""

    name = models.CharField(max_length=100, unique=True)
    logo = WebPImageField(upload_to=UniqueUploadPath('organizations'), null=True, blank=True)
    website = models.URLField(max_length=200, blank=True)

    def __str__(self) -> str:
        return self.name


class CareerStep(models.Model):
    """One place on a speaker's path. The site shows a speaker's steps as a row of logos, in `order`."""

    class Meta:
        ordering = ('order', 'id')
        constraints = [
            models.UniqueConstraint(fields=('speaker', 'organization'), name='core_careerstep_unique_organization'),
        ]

    speaker = models.ForeignKey(Speaker, on_delete=models.CASCADE, related_name='career')
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name='career_steps')
    order = models.PositiveSmallIntegerField(default=0)

    def __str__(self) -> str:
        return f'{self.speaker.name} - {self.organization.name}'


class Seminar(models.Model):
    sub_event = models.OneToOneField(SubEvent, on_delete=models.CASCADE)
    speaker = models.ForeignKey(
        Speaker,
        on_delete=models.RESTRICT,
        null=True,
        blank=True,
        help_text='Empty for a seminar announced before its speaker is known; the site then shows no speaker.',
    )

    def __str__(self) -> str:
        return f'{self.sub_event}'


class Workshop(BlurHashMixin, models.Model):
    name = models.TextField(max_length=100)
    description = models.TextField(max_length=5000, blank=True)
    poster = WebPImageField(upload_to=UniqueUploadPath('posters'), null=True, blank=True)
    thumbnail = WebPImageField(upload_to=UniqueUploadPath('thumbnails'), null=True, blank=True)

    BLURHASH_FIELDS = {'poster': 'poster_blurhash', 'thumbnail': 'thumbnail_blurhash'}
    poster_blurhash = blurhash_field()
    thumbnail_blurhash = blurhash_field()

    def __str__(self):
        return f'{self.name}'


class WorkshopSession(models.Model):
    workshop = models.ForeignKey(Workshop, on_delete=models.CASCADE)
    speaker = models.ForeignKey(Speaker, on_delete=models.RESTRICT)
    name = models.TextField(max_length=100)
    description = models.TextField(max_length=5000, blank=True)
    starting_time = models.TimeField()
    ending_time = models.TimeField()
    date = models.DateField()

    def __str__(self):
        return f'{self.workshop} - {self.name} - {self.speaker}'


class RoundTable(models.Model):
    sub_event = models.OneToOneField(SubEvent, on_delete=models.CASCADE)
    speakers = models.ManyToManyField(Speaker)

    def __str__(self) -> str:
        return f'{self.sub_event}'


class LabTalk(models.Model):
    sub_event = models.OneToOneField(SubEvent, on_delete=models.CASCADE)
    speaker = models.ForeignKey(Speaker, on_delete=models.RESTRICT)

    def __str__(self) -> str:
        return f'{self.sub_event}'


class PosterSession(models.Model):
    sub_event = models.OneToOneField(SubEvent, on_delete=models.CASCADE)
    speaker = models.ForeignKey(Speaker, on_delete=models.RESTRICT)

    def __str__(self) -> str:
        return f'{self.sub_event}'


class PosterSessionImage(models.Model):
    """A participant's poster-session submission, unique within one edition."""

    user = models.ForeignKey(User, on_delete=models.CASCADE)
    event = models.ForeignKey(Event, on_delete=models.PROTECT)
    image = models.FileField(upload_to=UniqueUploadPath('poster-images'))
    # Sent with the upload, or entered by the organisers in the admin for submissions that predate the field.
    title = models.CharField(max_length=300, blank=True, default='')
    # Set by the organisers in the admin. Only accepted posters are shown to visitors, can be voted for and are ranked.
    is_accepted = models.BooleanField(default=False)
    # The judges' place for this poster, decided offline and entered by the organisers in the admin. Empty for every
    # poster the judges did not place.
    judge_rank = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        choices=[(1, '1st'), (2, '2nd'), (3, '3rd')],
        help_text="The judges' place (1st to 3rd). Only an accepted poster can be placed; each place goes to one poster.",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=('user', 'event'), name='unique_poster_submission_per_user_event'),
            models.UniqueConstraint(
                fields=('event', 'judge_rank'),
                condition=models.Q(judge_rank__isnull=False),
                name='unique_poster_judge_rank_per_event',
                violation_error_message="Another poster of this edition already has this judges' place.",
            ),
            models.CheckConstraint(
                check=models.Q(judge_rank__isnull=True) | models.Q(judge_rank__in=(1, 2, 3), is_accepted=True),
                name='poster_judge_rank_accepted_1_to_3',
                violation_error_message="Only an accepted poster can get a judges' place, from 1st to 3rd.",
            ),
        ]

    def __str__(self):
        return f"Poster Image of {self.user.username} - {self.event}"


class PosterVote(models.Model):
    """One of a visitor's votes for the best posters of an edition. A visitor picks up to
    `core.services.POSTER_VOTES_PER_VOTER` different posters, each worth one vote, and can change them while voting is
    open. `event` repeats `poster.event` so a ballot is one indexed lookup (core.services keeps the two equal)."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='poster_votes')
    event = models.ForeignKey(Event, on_delete=models.PROTECT, related_name='poster_votes')
    # A withdrawn poster takes its votes with it.
    poster = models.ForeignKey(PosterSessionImage, on_delete=models.CASCADE, related_name='votes')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=('user', 'poster'), name='unique_poster_vote_per_user_poster'),
        ]
        indexes = [
            models.Index(fields=('event', 'poster'), name='core_postervote_event_poster'),
            models.Index(fields=('user', 'event'), name='core_postervote_user_event'),
        ]

    def __str__(self):
        return f'Vote of {self.user.username} for poster {self.poster_id} - {self.event}'


class LabLoungeBrochure(models.Model):
    """A lab's brochure for the Lab Lounge, sent by one of its members. One per user within one edition."""

    user = models.ForeignKey(User, on_delete=models.CASCADE)
    event = models.ForeignKey(Event, on_delete=models.PROTECT)
    lab_name = models.CharField(max_length=200)
    file = models.FileField(upload_to=UniqueUploadPath('lab-brochures'))
    uploaded_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=('user', 'event'), name='unique_lab_brochure_per_user_event'),
        ]

    def __str__(self):
        return f'{self.lab_name} brochure - {self.event}'
