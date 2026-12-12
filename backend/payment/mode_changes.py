"""
Changing a registration's mode of attendance (for example online ↔ in-person) within one edition.

Price. It starts from what the participant really paid for their mode of attendance, as recorded at checkout
(`PaymentRequest.mode_paid`; `manage.py snapshot_payment_prices` fills in older orders), plus or minus their earlier
changes. A change costs the new plan under the same discount minus that: `mode_price(new, discount) - paid`. So a code
is reused without spending a use and a fixed amount is never taken off twice, and a price edited after payment cannot
make anyone pay or get back the wrong amount. A registration that was free (a 100% code, a group code, or added by
hand) has no discount to reuse and pays the full difference between the plans. A credit is never more than what was
paid, so a free registration moving to a cheaper plan gets nothing back. The basis (original payment, discount, what it
paid for the mode) is frozen on the registration's first change.

After a downgrade, the registration cannot be upgraded again: going down and back up would otherwise keep what the
cheaper plan came with (such as a SpotPlayer licence) for free.

Add-ons of the plan left behind follow its `addons_on_mode_change`: refunded (removed, their price added to the refund),
kept, or the change is refused.

Which changes are allowed. The plan being left decides: `allow_mode_upgrade` lets its participants move to a dearer
plan, `allow_mode_downgrade` to a cheaper or equal one. Both are off until an organiser turns them on. The target must be
an open mode of attendance of the edition with room left. Changes close when the edition starts (Tehran date).

Flow. `quote_mode_change` prices a change for the frontend's confirmation dialog (asking the participant to confirm is
the frontend's job). `request_mode_change` records it: when money is due, it starts a bank payment and the change is
applied by `verify_mode_change` once the bank confirms it. Otherwise it is applied at once, and any refund is paid back
by hand by the organisers, who mark it refunded in the admin.

Concurrency. Every write locks the registration's row, and a registration with an unsettled bank payment cannot start
another change. So two changes can never both apply, and a payment can never be lost to a later change.
"""

import logging
from dataclasses import dataclass, field

from django.conf import settings
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.exceptions import APIException, NotFound, PermissionDenied

from participant.models import AddonPurchase, Participant, Participation, ParticipationPlan
from participant.services import EDITION_TIME_ZONE
from payment import pricing
from payment.gateway import PaymentGateway, TransactionStatus
from payment.models import ModeChange, ModeChangeAddonRefund, PaymentDiscount, PaymentRequest, PaymentStatus
from payment.services import PaymentPending, _error, _issue_license, validate_plans

logger = logging.getLogger(__name__)


class ModeChangeClosed(PermissionDenied):
    default_detail = 'This edition has started, so the mode of attendance can no longer be changed.'
    default_code = 'mode_change_closed'


class ModeChangeDisabled(PermissionDenied):
    default_code = 'mode_change_disabled'

    def __init__(self, kind: str):
        what = 'upgraded' if kind == ModeChange.Kind.UPGRADE else 'downgraded'
        super().__init__(f'Registrations for your current plan cannot be {what}.')


class UpgradeAfterDowngrade(PermissionDenied):
    default_detail = 'This registration has been downgraded, so it cannot be upgraded again.'
    default_code = 'upgrade_after_downgrade'


class PriceUnknown(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = 'We cannot price this change yet. Please contact support to change your mode of attendance.'
    default_code = 'mode_change_needs_support'


class ModeChangePending(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = 'A payment for an earlier change is still waiting for the bank. Please try again in a few minutes.'
    default_code = 'mode_change_pending'


@dataclass(frozen=True)
class RefundDetails:
    card_number: str = ''
    iban: str = ''
    account_holder: str = ''


@dataclass(frozen=True)
class AddonRefundLine:
    purchase: AddonPurchase
    amount: int


@dataclass(frozen=True)
class Basis:
    original_payment: PaymentRequest | None
    discount: PaymentDiscount | None
    original_mode_paid: int
    # Today's price of the plan that payment bought, to read what share of it was paid.
    original_plan_price: int


@dataclass(frozen=True)
class ModeChangeQuote:
    participation: Participation
    to_plan: ParticipationPlan
    basis: Basis
    mode_amount: int
    addon_refunds: list[AddonRefundLine] = field(default_factory=list)

    @property
    def from_plan(self) -> ParticipationPlan:
        return self.participation.plan

    @property
    def kind(self) -> str:
        return change_kind(self.from_plan, self.to_plan)

    @property
    def net(self) -> int:
        return self.mode_amount - sum(line.amount for line in self.addon_refunds)

    @property
    def amount_due(self) -> int:
        return max(0, self.net)

    @property
    def refund_amount(self) -> int:
        return max(0, -self.net)


# --- Pricing -------------------------------------------------------------------------------------------------------


def change_kind(from_plan: ParticipationPlan, to_plan: ParticipationPlan) -> str:
    return ModeChange.Kind.UPGRADE if to_plan.price > from_plan.price else ModeChange.Kind.DOWNGRADE


def mode_registration(participant: Participant, event_id: int, *, lock: bool = False) -> Participation:
    registration = (
        Participation.objects.select_related('plan__event', 'spotplayer_license')
        .filter(participant=participant, plan__event_id=event_id, plan__kind=ParticipationPlan.KIND_MODE)
        .order_by('pk')
        .first()
    )
    if registration is None:
        raise NotFound('You are not registered for this edition.', code='not_registered')
    if lock:
        # Locked by primary key alone, then read again: a lock query that joins the plan would, once a concurrent change
        # moved the registration to another plan, re-check it against the old plan's row and find nothing.
        Participation.objects.select_for_update().only('pk').get(pk=registration.pk)
        registration = Participation.objects.select_related('plan__event', 'spotplayer_license').get(pk=registration.pk)
    return registration


def pricing_basis(participation: Participation) -> Basis:
    first = (
        ModeChange.objects.filter(participation=participation)
        .exclude(status=ModeChange.Status.FAILED)
        .select_related('original_payment', 'discount', 'from_plan')
        .order_by('pk')
        .first()
    )
    if first is not None:
        return Basis(first.original_payment, first.discount, first.original_mode_paid, first.from_plan.price)

    payment = (
        PaymentRequest.objects.filter(
            participant_id=participation.participant_id, status=PaymentStatus.PAID, plans=participation.plan
        )
        .select_related('discount')
        .order_by('-timestamp', '-pk')
        .first()
    )
    if payment is None:  # Registered by hand: nothing was paid.
        return Basis(None, None, 0, participation.plan.price)
    paid = payment.mode_paid
    if paid is None:
        # An order from before the snapshot that `snapshot_payment_prices` has not reached. Guessing from today's
        # prices could cost the organisers money, so support settles it instead.
        logger.warning('Payment %s has no price snapshot; its mode change needs support', payment.pk)
        raise PriceUnknown()
    # A free registration has no discount to carry over: it pays the full difference.
    return Basis(payment, payment.discount if paid else None, paid, participation.plan.price)


def paid_towards_mode(participation: Participation, basis: Basis) -> int:
    changes = ModeChange.objects.filter(participation=participation, status=ModeChange.Status.COMPLETED)
    return basis.original_mode_paid + (changes.aggregate(total=Sum('mode_amount'))['total'] or 0)


def _addon_refunds(participation: Participation) -> list[AddonRefundLine]:
    plan = participation.plan
    purchases = list(
        AddonPurchase.objects.filter(participant_id=participation.participant_id, addon__plan=plan)
        .select_related('addon', 'payment__discount')
        .prefetch_related('payment__addon_lines')
        .order_by('pk')
    )
    if not purchases or plan.addons_on_mode_change == ParticipationPlan.ADDONS_KEEP:
        return []
    if plan.addons_on_mode_change == ParticipationPlan.ADDONS_BLOCK:
        raise _error(
            'You hold add-ons of your current plan, so please ask the organisers to change your mode of attendance.',
            'addons_block_mode_change',
        )
    lines = []
    for purchase in purchases:
        lines.append(AddonRefundLine(purchase=purchase, amount=_addon_paid(purchase)))
    return lines


def _addon_paid(purchase: AddonPurchase) -> int:
    """What the participant paid for these units, as recorded at checkout."""
    payment = purchase.payment
    # Units an organiser added by hand were not paid for, so they are removed without a refund.
    if payment is None or payment.status != PaymentStatus.PAID:
        return 0
    line = next((line for line in payment.addon_lines.all() if line.addon_id == purchase.addon_id), None)
    if line is not None and line.paid is not None:
        # Never more than these units cost at the price recorded for the order's whole line.
        return line.paid * min(purchase.quantity, line.quantity) // line.quantity
    # Unknown: nothing is refunded rather than a guess; support settles it if the participant asks.
    logger.warning('Payment %s has no price snapshot for add-on %s; refunding nothing', payment.pk, purchase.addon_id)
    return 0


def _ensure_open(participation: Participation) -> None:
    if timezone.localdate(timezone=EDITION_TIME_ZONE) >= participation.plan.event.starting_date:
        raise ModeChangeClosed()


def _price(participation: Participation, to_plan: ParticipationPlan) -> ModeChangeQuote:
    _ensure_open(participation)
    if to_plan.kind != ParticipationPlan.KIND_MODE or to_plan.event_id != participation.plan.event_id:
        raise serializers.ValidationError(
            {'plan': "Choose another mode of attendance of this edition."}, code='invalid_plan'
        )
    if to_plan.pk == participation.plan_id:
        raise serializers.ValidationError({'plan': 'You are already registered for this plan.'}, code='same_plan')
    _ensure_allowed(participation, to_plan)
    validate_plans([to_plan])  # open, not full

    basis = pricing_basis(participation)
    paid = paid_towards_mode(participation, basis)
    if basis.original_mode_paid:
        cost = pricing.cautious_mode_price(
            to_plan,
            basis.discount,
            original_paid=basis.original_mode_paid,
            original_price=basis.original_plan_price,
        )
        delta = cost - paid
    else:  # A free registration: the full difference, never a credit beyond what later upgrades cost.
        delta = to_plan.price - participation.plan.price
    if delta < 0:
        delta = -min(-delta, paid)
    return ModeChangeQuote(
        participation=participation,
        to_plan=to_plan,
        basis=basis,
        mode_amount=delta,
        addon_refunds=_addon_refunds(participation),
    )


def _ensure_allowed(participation: Participation, to_plan: ParticipationPlan) -> None:
    """The plan being left decides, with switches that are off until an organiser turns them on. A registration that
    has been downgraded is never upgraded again."""
    from_plan = participation.plan
    kind = change_kind(from_plan, to_plan)
    allowed = from_plan.allow_mode_upgrade if kind == ModeChange.Kind.UPGRADE else from_plan.allow_mode_downgrade
    if not allowed:
        raise ModeChangeDisabled(kind)
    if kind == ModeChange.Kind.UPGRADE and ModeChange.objects.filter(
        participation=participation, kind=ModeChange.Kind.DOWNGRADE, status=ModeChange.Status.COMPLETED
    ).exists():
        raise UpgradeAfterDowngrade()


def quote_mode_change(participant: Participant, event_id: int, to_plan: ParticipationPlan) -> ModeChangeQuote:
    return _price(mode_registration(participant, event_id), to_plan)


# --- Requesting, paying and applying ---------------------------------------------------------------------------------


@transaction.atomic
def request_mode_change(
    participant: Participant,
    event_id: int,
    to_plan: ParticipationPlan,
    *,
    refund: RefundDetails,
) -> tuple[ModeChange, str | None]:
    """Records the change and returns it with where to send the participant: the bank when money is due, else None
    (the change is already applied)."""
    participation = mode_registration(participant, event_id, lock=True)
    for pending in ModeChange.objects.select_for_update().filter(
        participation=participation, status=ModeChange.Status.PENDING
    ):
        _settle(pending)
        if pending.status == ModeChange.Status.PENDING:
            raise ModeChangePending()
        if pending.status == ModeChange.Status.COMPLETED:  # It was paid after all: price from where it moved them.
            participation.refresh_from_db()

    quote = _price(participation, to_plan)
    if quote.refund_amount:
        _require_refund_details(refund)

    change = ModeChange.objects.create(
        participant=participant,
        participation=participation,
        event_id=event_id,
        from_plan=quote.from_plan,
        to_plan=to_plan,
        kind=quote.kind,
        original_payment=quote.basis.original_payment,
        discount=quote.basis.discount,
        original_mode_paid=quote.basis.original_mode_paid,
        mode_amount=quote.mode_amount,
        amount_due=quote.amount_due,
        refund_amount=quote.refund_amount,
        refund_card_number=refund.card_number if quote.refund_amount else '',
        refund_iban=refund.iban if quote.refund_amount else '',
        refund_account_holder=refund.account_holder if quote.refund_amount else '',
    )
    ModeChangeAddonRefund.objects.bulk_create(
        ModeChangeAddonRefund(
            mode_change=change,
            purchase=line.purchase,
            addon=line.purchase.addon,
            quantity=line.purchase.quantity,
            amount=line.amount,
        )
        for line in quote.addon_refunds
    )

    if quote.amount_due == 0:
        _apply(change, participation)
        return change, None

    info = participant.info
    transaction_ = PaymentGateway().create_transaction(
        user_id=participant.pk,
        amount=quote.amount_due,
        discount=0,
        goods=[f'{quote.from_plan} → {to_plan}'],
        callback_url=f'{settings.PAYMENT_CALLBACK_URL}/mode-change/{change.pk}',
        name=f'{info.first_name} {info.last_name}'.strip() if info else '',
        phone=info.phone_number if info else '',
        email=participant.user.email,
    )
    change.order_id = transaction_.order_id
    change.save(update_fields=['order_id'])
    logger.info('Mode change %s started: %s Rial for participant %s', change.pk, quote.amount_due, participant.pk)
    return change, transaction_.redirect_url


def _require_refund_details(refund: RefundDetails) -> None:
    missing = {
        name: 'Required for the refund.'
        for name, value in (
            ('refund_card_number', refund.card_number),
            ('refund_iban', refund.iban),
            ('refund_account_holder', refund.account_holder),
        )
        if not value
    }
    if missing:
        raise serializers.ValidationError(missing, code='refund_details_required')


def verify_mode_change(participant: Participant, change_id: int) -> ModeChange:
    """Idempotent, like payment verification: the frontend's /callback/mode-change/<id> calls it on every visit."""
    with transaction.atomic():
        try:
            change = ModeChange.objects.select_for_update(of=('self',)).get(pk=change_id, participant=participant)
        except ModeChange.DoesNotExist:
            raise NotFound('Mode change not found.')
        _settle(change)
        if change.status == ModeChange.Status.PENDING:
            raise PaymentPending()
    return change


def _settle(change: ModeChange) -> None:
    """Asks the bank about a pending, locked change and applies or fails it. Leaves it pending while the bank does."""
    if change.status != ModeChange.Status.PENDING:
        return
    if not change.order_id:  # Never reached the bank.
        _fail(change)
        return
    state = PaymentGateway().status(change.order_id)
    if state == TransactionStatus.SUCCESS:
        participation = (
            Participation.objects.select_for_update(of=('self',))
            .select_related('spotplayer_license')
            .filter(pk=change.participation_id)
            .first()
        )
        if participation is None:
            # An organiser deleted the registration while the bank was paid: someone has to settle it by hand.
            change.status = ModeChange.Status.NEEDS_REVIEW
            change.save(update_fields=['status'])
            logger.error('Mode change %s was paid but its registration is gone; it needs an organiser', change.pk)
            return
        _apply(change, participation)
    elif state in (TransactionStatus.FAILED, TransactionStatus.TIMEOUT):
        _fail(change)


def _fail(change: ModeChange) -> None:
    change.status = ModeChange.Status.FAILED
    change.save(update_fields=['status'])
    logger.info('Mode change %s failed', change.pk)


def _apply(change: ModeChange, participation: Participation) -> None:
    """Moves the (locked) registration to the new plan and removes the refunded add-ons. Stream access, certificates
    and the dashboard follow the registration's plan, so they move with it."""
    if participation.plan_id != change.from_plan_id:
        # Only an organiser editing the registration by hand gets here; the money is in, so the change still applies.
        logger.warning('Mode change %s applied to a registration that is no longer on its from-plan', change.pk)
    participation.plan = change.to_plan
    if participation.spotplayer_license_id is None and change.to_plan.spotplayer_course_id is not None:
        participation.spotplayer_license = _issue_license(change.participant, [change.to_plan.spotplayer_course])
    participation.save(update_fields=['plan', 'spotplayer_license'])

    refunded = change.addon_refunds.exclude(purchase=None).values_list('purchase_id', flat=True)
    AddonPurchase.objects.filter(pk__in=list(refunded)).delete()

    change.status = ModeChange.Status.COMPLETED
    change.completed_at = timezone.now()
    change.save(update_fields=['status', 'completed_at'])
    logger.info(
        'Mode change %s applied for participant %s: due %s, refund %s Rial',
        change.pk,
        change.participant_id,
        change.amount_due,
        change.refund_amount,
    )


# --- Organisers ----------------------------------------------------------------------------------------------------


def mark_refunded(changes, *, by, reference: str = '') -> int:
    """Records that the organisers paid these refunds by hand. Only applied changes that still owe one are touched,
    with a conditional UPDATE, so a refund is never marked twice."""
    owed = changes.filter(status=ModeChange.Status.COMPLETED, refund_amount__gt=0, refunded_at__isnull=True)
    fields = {'refunded_at': timezone.now(), 'refunded_by': by}
    if reference:
        fields['refund_reference'] = reference
    return owed.update(**fields)
