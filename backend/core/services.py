from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Count, F, QuerySet, Window
from django.db.models.functions import Rank
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.exceptions import APIException, PermissionDenied

from core.models import Event, LabLoungeBrochure, PosterSessionImage, PosterVote
from participant.models import Participation, ParticipationPlan


class PosterAlreadySubmitted(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = 'A poster has already been submitted for this edition; replace it instead.'
    default_code = 'poster_already_submitted'


class BrochureAlreadySubmitted(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = 'A brochure has already been submitted for this edition; replace it instead.'
    default_code = 'brochure_already_submitted'


def poster_submission_event(event_id: int | None) -> Event:
    # Unscoped URLs belong to the original WSS 10 submissions, never to a moving "current" edition.
    lookup = {'pk': event_id} if event_id is not None else {'order': 10}
    return get_object_or_404(Event, **lookup)


@transaction.atomic
def create_poster_submission(*, user, event: Event, image, title: str = '') -> PosterSessionImage:
    # Lock a row that exists even before the first submission. Concurrent creates must not upload orphan files.
    get_user_model().objects.select_for_update().only('pk').get(pk=user.pk)
    if PosterSessionImage.objects.filter(user=user, event=event).exists():
        raise PosterAlreadySubmitted()
    return PosterSessionImage.objects.create(user=user, event=event, image=image, title=title)


@transaction.atomic
def create_lab_brochure(*, user, event: Event, lab_name: str, file) -> LabLoungeBrochure:
    # Same lock as the poster: two concurrent first uploads must not both reach the bucket.
    get_user_model().objects.select_for_update().only('pk').get(pk=user.pk)
    if LabLoungeBrochure.objects.filter(user=user, event=event).exists():
        raise BrochureAlreadySubmitted()
    return LabLoungeBrochure.objects.create(user=user, event=event, lab_name=lab_name, file=file)


# --- Visitors' choice: votes for the best posters of an edition ----------------------------------------------------

# How many places the ranking awards. Tied posters share a place, so more than this many posters can be listed.
POSTER_RANKING_PLACES = 3
# How many different posters each visitor can vote for. Every vote counts the same.
POSTER_VOTES_PER_VOTER = 3
# The in-person modes of attendance are named "In Person …". The frontend's `isInPersonMode` reads them the same way.
IN_PERSON_MODE_PREFIX = 'in person'


class PosterVotingNotOpen(PermissionDenied):
    default_detail = 'Voting for this edition\'s posters has not opened yet.'
    default_code = 'poster_voting_not_open'


class PosterVotingClosed(PermissionDenied):
    default_detail = 'Voting for this edition\'s posters has closed.'
    default_code = 'poster_voting_closed'


class PosterRankingNotPublished(PermissionDenied):
    default_detail = 'The poster ranking is published once voting has closed.'
    default_code = 'poster_ranking_not_published'


class NotRegisteredForEdition(PermissionDenied):
    default_detail = 'Only participants registered for this edition can view and vote for its posters.'
    default_code = 'not_registered'


class NotAttendingInPerson(PermissionDenied):
    default_detail = 'Only participants registered to attend in person can vote for posters.'
    default_code = 'not_in_person'


def ensure_poster_voting_open(event: Event) -> None:
    """Votes can be cast, changed and withdrawn from `poster_voting_opens_at` until `poster_voting_closes_at`, both set
    by the organisers on the edition. An edition without a window never opens."""
    now = timezone.now()
    if event.poster_voting_opens_at is None or now < event.poster_voting_opens_at:
        raise PosterVotingNotOpen()
    if now >= event.poster_voting_closes_at:
        raise PosterVotingClosed()


def poster_ranking_published(event: Event) -> bool:
    """The ranking goes public the moment voting closes, so it can be announced at the closing ceremony."""
    return event.poster_voting_closes_at is not None and timezone.now() >= event.poster_voting_closes_at


def ensure_registered(user, event: Event) -> None:
    # Signing up is free, so registration (a paid plan of the edition) is what keeps one person to one vote.
    if not Participation.objects.filter(participant__user=user, plan__event=event).exists():
        raise NotRegisteredForEdition()


def accepted_posters(event: Event) -> QuerySet[PosterSessionImage]:
    """The posters visitors see and vote for, with what `PosterSerializer` renders already loaded."""
    return (
        PosterSessionImage.objects.filter(event=event, is_accepted=True)
        .select_related('user__participant__info')
        .order_by('pk')
    )


def attends_in_person(user, event: Event) -> bool:
    # The posters hang at the venue, so only the people who can see them in person vote for them.
    return Participation.objects.filter(
        participant__user=user,
        plan__event=event,
        plan__kind=ParticipationPlan.KIND_MODE,
        plan__mode_of_attendance__name__istartswith=IN_PERSON_MODE_PREFIX,
    ).exists()


def get_poster_ballot(user, event: Event) -> dict:
    """The user's votes in the edition, whether they may vote, and the voting window. Registered participants only."""
    ensure_registered(user, event)
    votes = list(PosterVote.objects.filter(user=user, event=event).only('poster_id', 'updated_at').order_by('pk'))
    return {
        'posters': [vote.poster_id for vote in votes],
        'updated_at': max((vote.updated_at for vote in votes), default=None),
        'can_vote': attends_in_person(user, event),
        'max_votes': POSTER_VOTES_PER_VOTER,
        'voting_opens_at': event.poster_voting_opens_at,
        'voting_closes_at': event.poster_voting_closes_at,
    }


@transaction.atomic
def save_poster_ballot(*, user, event: Event, poster_ids: list[int]) -> dict:
    """Replaces the user's votes in the edition with one vote for each of `poster_ids` (distinct, at most
    `POSTER_VOTES_PER_VOTER`, checked by the serializer). An empty list withdraws every vote. Votes kept from the
    previous ballot keep their row."""
    ensure_poster_voting_open(event)
    ensure_registered(user, event)
    if not attends_in_person(user, event):
        raise NotAttendingInPerson()
    # The voter's row serialises their concurrent ballots, so two of them can never add up to more than the cap.
    get_user_model().objects.select_for_update().only('pk').get(pk=user.pk)
    # Locking the posters keeps them from being withdrawn or un-accepted between this check and the commit.
    posters = list(
        PosterSessionImage.objects.select_for_update()
        .only('pk', 'user_id')
        .filter(pk__in=poster_ids, event=event, is_accepted=True)
    )
    if len(posters) != len(poster_ids):
        raise serializers.ValidationError(
            {'posters': "Choose only this edition's accepted posters."}, code='invalid_poster'
        )
    if any(poster.user_id == user.pk for poster in posters):
        raise serializers.ValidationError({'posters': 'You cannot vote for your own poster.'}, code='own_poster')

    ballot = PosterVote.objects.filter(user=user, event=event)
    ballot.exclude(poster_id__in=poster_ids).delete()
    kept = set(ballot.values_list('poster_id', flat=True))
    PosterVote.objects.bulk_create(
        [PosterVote(user=user, event=event, poster_id=pk) for pk in poster_ids if pk not in kept]
    )
    return get_poster_ballot(user, event)


def poster_ranking(event: Event) -> dict[str, list[PosterSessionImage]]:
    """The edition's winning posters in two independent rankings, best first:

    - `judges`: the places the judges gave offline (`judge_rank`, entered in the admin), at most one poster each.
    - `visitors`: the registered participants' votes, each poster annotated with `vote_count` and `rank`. Standard
      competition ranking: tied posters share a place and the next is skipped (1, 2, 2, 4), so a tie for third lists
      every poster tied there. Posters without a vote, or no longer accepted, are never ranked.

    Published only once voting has closed, so neither a running count nor an early verdict can sway the votes still
    to come.
    """
    if not poster_ranking_published(event):
        raise PosterRankingNotPublished()
    posters = accepted_posters(event)
    judges = posters.filter(judge_rank__isnull=False).order_by('judge_rank')
    visitors = (
        posters.annotate(vote_count=Count('votes'))
        .filter(vote_count__gt=0)
        .annotate(rank=Window(Rank(), order_by=F('vote_count').desc()))
        .filter(rank__lte=POSTER_RANKING_PLACES)
        .order_by('rank', 'pk')
    )
    return {'judges': list(judges), 'visitors': list(visitors)}
