import logging
import secrets
from zoneinfo import ZoneInfo

from django.conf import settings
from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.mail import EmailMultiAlternatives
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.template.loader import render_to_string
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework_simplejwt.token_blacklist.models import (
    BlacklistedToken,
    OutstandingToken,
)

from core.models import Event
from core.services import IN_PERSON_MODE_PREFIX
from participant.models import CV, Participant, ParticipantInfo, Participation, ParticipationPlan
from participant.signals import delete_stored_file
from payment.models import PaymentRequest, PaymentStatus

User = get_user_model()
logger = logging.getLogger(__name__)

INVALID_RESET_LINK = 'This reset link is invalid or has expired. Please request a new one.'


def normalize_email(email: str) -> str:
    return email.strip().lower()


def get_participant(user) -> Participant:
    """The participant behind a signed-in account. Admin-only accounts have none."""
    try:
        return Participant.objects.select_related('user', 'info').get(user=user)
    except Participant.DoesNotExist:
        raise NotFound('This account has no participant profile.', code='participant_not_found')


def check_password_strength(password: str, user) -> None:
    """Django's AUTH_PASSWORD_VALIDATORS, reported as a DRF error on `password`."""
    try:
        password_validation.validate_password(password, user=user)
    except DjangoValidationError as error:
        raise serializers.ValidationError({'password': list(error.messages)}, code='weak_password')


# --- Sign-up -------------------------------------------------------------------------------------------------------


def email_is_taken(email: str) -> bool:
    return User.objects.filter(email__iexact=email).exists()


@transaction.atomic
def register_participant(email: str, password: str) -> Participant:
    email = normalize_email(email)
    try:
        user = User.objects.create_user(username=email, email=email, password=password)
    except IntegrityError:
        # Lost a race with a concurrent sign-up for the same address.
        raise serializers.ValidationError({'email': 'An account with this email already exists.'}, code='email_taken')
    info = ParticipantInfo.objects.create(is_open_to_work=True)
    return Participant.objects.create(user=user, info=info)


def get_or_create_profile(participant: Participant) -> ParticipantInfo:
    if participant.info is None:
        participant.info = ParticipantInfo.objects.create(is_open_to_work=True)
        participant.save(update_fields=['info'])
    return participant.info


# --- Passwords -----------------------------------------------------------------------------------------------------


def _participant_accounts(email: str):
    return User.objects.filter(email__iexact=normalize_email(email), is_active=True, participant__isnull=False)


def _reset_link_lifetime(seconds: int) -> str:
    for unit, scale in (('hour', 3600), ('minute', 60), ('second', 1)):
        if seconds % scale == 0:
            count = seconds // scale
            return f'{count} {unit}{"s" if count != 1 else ""}'


NO_ACCOUNT_FOR_EMAIL = 'No account found with this email. Check the address, or sign up.'


def send_password_reset(email: str) -> None:
    """
    Emails a reset link to every participant account with this address, or fails with `account_not_found` when none
    uses it (sign-up already says when an email is taken, so this reveals nothing new). A delivery failure is logged
    rather than reported.
    """
    users = list(_participant_accounts(email))
    if not users:
        raise serializers.ValidationError({'email': NO_ACCOUNT_FOR_EMAIL}, code='account_not_found')
    for user in users:
        token = default_token_generator.make_token(user)
        context = {
            'site_url': settings.FRONTEND_ORIGIN,
            'reset_url': f'{settings.FRONTEND_ORIGIN}/reset-password/{token}',
            'lifetime': _reset_link_lifetime(settings.PASSWORD_RESET_TIMEOUT),
        }
        try:
            message = EmailMultiAlternatives(
                subject='Reset your WSS password',
                body=render_to_string('participant/email/password_reset.txt', context),
                from_email=settings.SERVER_EMAIL,
                to=[user.email],
                headers={'x-liara-tag': 'password-reset'},
            )
            message.attach_alternative(
                render_to_string('participant/email/password_reset.html', context), 'text/html'
            )
            message.send(fail_silently=False)
        except Exception:
            logger.exception('Could not send the password reset email to user %s', user.pk)


@transaction.atomic
def reset_password(email: str, token: str, password: str) -> None:
    """Sets a new password if `token` is valid for an account with this email, and signs out its other sessions."""
    for user in _participant_accounts(email):
        if default_token_generator.check_token(user, token):
            check_password_strength(password, user)
            user.set_password(password)
            user.save(update_fields=['password'])
            revoke_refresh_tokens(user)
            return
    raise serializers.ValidationError({'token': INVALID_RESET_LINK}, code='invalid_token')


def revoke_refresh_tokens(user) -> None:
    """Blacklists every refresh token of the account, so a stolen session cannot outlive a password reset."""
    outstanding = OutstandingToken.objects.filter(user=user).exclude(blacklistedtoken__isnull=False)
    BlacklistedToken.objects.bulk_create([BlacklistedToken(token=token) for token in outstanding])


def change_password(user, old_password: str, new_password: str) -> None:
    if not user.check_password(old_password):
        raise serializers.ValidationError({'old_password': 'Your current password is not correct.'}, code='invalid')
    check_password_strength(new_password, user)
    user.set_password(new_password)
    user.save(update_fields=['password'])


# --- CV ------------------------------------------------------------------------------------------------------------

# Editions run in Tehran: "the edition has not ended" is judged by the date there, not the server's UTC date.
EDITION_TIME_ZONE = ZoneInfo('Asia/Tehran')


class CVSubmissionClosed(PermissionDenied):
    default_detail = 'This edition has ended, so its CVs can no longer be changed.'
    default_code = 'cv_submission_closed'


def cv_event(event_id: int) -> Event:
    return get_object_or_404(Event, pk=event_id)


def cv_submission_open(event: Event) -> bool:
    """A CV can be sent or replaced until the edition's last day is over. Withdrawing one is always allowed."""
    return timezone.localdate(timezone=EDITION_TIME_ZONE) <= event.ending_date


def get_cv(user, event: Event) -> CV:
    try:
        return CV.objects.get(user=user, event=event)
    except CV.DoesNotExist:
        raise NotFound('You have not uploaded a CV for this edition.', code='cv_not_found')


@transaction.atomic
def save_cv(*, user, event: Event, file) -> tuple[CV, bool]:
    """Creates or replaces the user's CV for this edition; returns it and whether it was created. Never touches the
    CVs of other editions."""
    if not cv_submission_open(event):
        raise CVSubmissionClosed()
    # Lock a row that exists before the first upload, so two concurrent first uploads cannot both create.
    User.objects.select_for_update().only('pk').get(pk=user.pk)
    cv = CV.objects.filter(user=user, event=event).first()
    created = cv is None
    previous = None if created else cv.file.name
    if created:
        cv = CV(user=user, event=event)
    cv.file = file
    cv.file_name = file.name
    cv.size = file.size
    cv.save()
    if previous:
        delete_stored_file(cv.file.storage, previous)
    return cv, created


def delete_cv(user, event: Event) -> None:
    # The stored file goes with the row (participant.signals).
    get_cv(user, event).delete()


# --- Referrals -----------------------------------------------------------------------------------------------------

# No 0/O or 1/I, so a code read aloud or copied by hand still works. 32^8 codes: collisions are retried, not expected.
REFERRAL_CODE_ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
REFERRAL_CODE_LENGTH = 8
_REFERRAL_CODE_ATTEMPTS = 5


def normalize_referral_code(code: str) -> str:
    return code.strip().upper()


def get_or_create_referral_code(participant: Participant) -> str:
    """The participant's referral code, created on first use and never changed after that.

    Written with a conditional UPDATE, so two first requests at once cannot store two different codes: the loser
    re-reads the winner's.
    """
    if participant.referral_code:
        return participant.referral_code
    for attempt in range(_REFERRAL_CODE_ATTEMPTS):
        code = ''.join(secrets.choice(REFERRAL_CODE_ALPHABET) for _ in range(REFERRAL_CODE_LENGTH))
        try:
            with transaction.atomic():
                Participant.objects.filter(pk=participant.pk, referral_code__isnull=True).update(referral_code=code)
            break
        except IntegrityError:  # Someone else already holds this code.
            if attempt == _REFERRAL_CODE_ATTEMPTS - 1:
                raise
    participant.referral_code = Participant.objects.values_list('referral_code', flat=True).get(pk=participant.pk)
    return participant.referral_code


def referred_count(referrer: Participant, event_id: int) -> int:
    """How many people registered for this edition with the referrer's code: distinct payers of paid payments, so a
    person who later buys a workshop still counts once. Nothing about who they are leaves this function."""
    return (
        PaymentRequest.objects.filter(referrer=referrer, status=PaymentStatus.PAID, plans__event_id=event_id)
        .values('participant_id')
        .distinct()
        .count()
    )


# --- ID cards ------------------------------------------------------------------------------------------------------

# `p` + the edition's year + the in-person participation id: p20264844. The printed badges use the same IDs, so do not
# change the format. Staff (`s`) and guests (`g`) get theirs by hand.
PARTICIPANT_ID_PREFIX = 'p'
PARTICIPANT_ID_DIGITS = 4


class NoInPersonRegistration(NotFound):
    default_detail = 'Only participants registered to attend this edition in person have an ID card.'
    default_code = 'no_in_person_registration'


def participant_id(participation: Participation) -> str:
    """The participant's ID for the edition, as printed on their badge."""
    year = participation.plan.event.starting_date.year
    return f'{PARTICIPANT_ID_PREFIX}{year}{participation.pk:0{PARTICIPANT_ID_DIGITS}d}'


def get_id_card(user, event: Event) -> dict:
    """`{participant_id, first_name, last_name}` for the user's in-person registration in the edition.

    A mode change moves the same row to another plan (payment.mode_changes), so the ID survives it. A participant
    registered twice for an in-person mode keeps the ID of the first registration.
    """
    participation = (
        Participation.objects.filter(
            participant__user=user,
            plan__event=event,
            plan__kind=ParticipationPlan.KIND_MODE,
            plan__mode_of_attendance__name__istartswith=IN_PERSON_MODE_PREFIX,
        )
        .select_related('plan__event', 'info', 'participant__info')
        .order_by('pk')
        .first()
    )
    if participation is None:
        raise NoInPersonRegistration()
    # The name they registered with; the current profile only for registrations made without one.
    info = participation.info or participation.participant.info
    return {
        'participant_id': participant_id(participation),
        'first_name': info.first_name if info else '',
        'last_name': info.last_name if info else '',
    }
