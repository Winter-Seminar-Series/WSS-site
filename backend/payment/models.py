from django.conf import settings
from django.contrib.postgres.fields import ArrayField
from django.core.validators import MinValueValidator
from django.db import models

from core.models import Event
from participant.models import AddonPurchase, Participant, Participation, ParticipationPlan, PlanAddon
from payment import pricing


class PaymentDiscount(models.Model):
    """A discount code for one edition. `count` is the number of uses left; -1 means unlimited."""

    UNLIMITED = -1

    event = models.ForeignKey(Event, on_delete=models.CASCADE, blank=True)
    code = models.CharField(max_length=50, blank=False, unique=True)
    percentage = models.DecimalField(max_digits=5, decimal_places=2, default=0.0)
    amount = models.IntegerField(default=0)
    count = models.IntegerField(default=UNLIMITED)

    def __str__(self) -> str:
        return f'{self.code}'

    @property
    def is_available(self) -> bool:
        return self.count == self.UNLIMITED or self.count > 0


class PaymentStatus(models.TextChoices):
    PENDING = 'pending', 'Pending'
    PAID = 'paid', 'Paid'
    FAILED = 'failed', 'Failed'


class PaymentRecord(models.Model):
    """
    State shared by single and group payments. `status` is the source of truth; `paid` mirrors it for the
    existing reports (Metabase) and is only written through `set_status`.
    """

    status = models.CharField(max_length=10, choices=PaymentStatus.choices, default=PaymentStatus.PENDING)
    paid = models.BooleanField(default=False)
    timestamp = models.DateTimeField(auto_now_add=True)
    order_id = models.CharField(max_length=100, blank=True)

    class Meta:
        abstract = True

    def set_status(self, status: PaymentStatus) -> None:
        self.status = status
        self.paid = status == PaymentStatus.PAID
        self.save(update_fields=['status', 'paid'])


class PaymentRequest(PaymentRecord):
    plans = models.ManyToManyField(ParticipationPlan)
    participant = models.ForeignKey(Participant, on_delete=models.CASCADE)
    # PROTECT: deleting a code that has been used must not delete the payments (and the record of what they paid).
    discount = models.ForeignKey(PaymentDiscount, on_delete=models.PROTECT, null=True, blank=True)
    # Whose referral code the payer entered. Only set on the payer's first registration in an edition; it changes
    # nothing about the price. SET_NULL: deleting the referrer's account must not delete someone else's payment.
    referrer = models.ForeignKey(
        Participant, on_delete=models.SET_NULL, null=True, blank=True, related_name='referred_payments'
    )
    # Rial paid for the mode of attendance in this order (0 without one), recorded at checkout because prices change.
    # Empty for orders that predate it until `manage.py snapshot_payment_prices` fills them in.
    mode_paid = models.PositiveIntegerField(null=True, blank=True)

    def __str__(self) -> str:
        return f'{self.participant} - {self.timestamp}'

    def get_price(self) -> tuple[int, int]:
        """(total, payable) in Rial."""
        price = pricing.quote(self.plans.all(), self.discount, self.addon_lines.all())
        return price.total, price.payable


class PaymentRequestAddon(models.Model):
    """Units of an add-on in a payment. They become an AddonPurchase once the payment is fulfilled."""

    payment = models.ForeignKey(PaymentRequest, on_delete=models.CASCADE, related_name='addon_lines')
    addon = models.ForeignKey(PlanAddon, on_delete=models.PROTECT, related_name='payment_lines')
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    # Rial paid for these units, discount included, recorded at checkout (see PaymentRequest.mode_paid).
    paid = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=('payment', 'addon'), name='unique_addon_per_payment')]

    def __str__(self) -> str:
        return f'{self.addon} × {self.quantity}'


class GroupPaymentRequest(PaymentRecord):
    """One participant pays a mode of attendance for a group; everyone in it then gets a free registration code."""

    plan = models.ForeignKey(ParticipationPlan, on_delete=models.CASCADE)
    participant = models.ForeignKey(Participant, on_delete=models.CASCADE)
    participant_numbers = models.IntegerField(default=1)
    discount = models.ForeignKey(PaymentDiscount, on_delete=models.PROTECT, null=True, blank=True)
    group_discount_percentage = models.DecimalField(max_digits=5, decimal_places=2, default=0.0)
    participant_emails = ArrayField(models.EmailField(), blank=True, default=list)

    def __str__(self) -> str:
        return f'{self.participant} + {len(self.participant_emails)} - {self.timestamp}'

    def save(self, *args, **kwargs):
        self.group_discount_percentage = pricing.group_discount_percentage(self.participant_numbers)
        super().save(*args, **kwargs)

    @property
    def all_participants(self) -> list[Participant]:
        """The payer first, then everyone they paid for."""
        others = Participant.objects.filter(user__email__in=self.participant_emails).select_related('user')
        return [self.participant, *others]

    def get_price(self) -> tuple[int, int]:
        """(total, payable) in Rial."""
        price = pricing.group_quote(self.plan, self.participant_numbers, self.discount)
        return price.total, price.payable


class PaymentReminder(models.Model):
    """How many reminder emails a person has had about their unpaid payments for one edition, kept on their oldest
    account (legacy accounts share email addresses)."""

    participant = models.ForeignKey(Participant, on_delete=models.CASCADE, related_name='payment_reminders')
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='payment_reminders')
    count = models.PositiveIntegerField(default=0)
    last_sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=('participant', 'event'), name='unique_payment_reminder_per_event')
        ]

    def __str__(self) -> str:
        return f'{self.participant} - {self.event}: {self.count}'


class ModeChange(models.Model):
    """A participant moving their registration from one mode of attendance to another in the same edition.

    The price is the difference between the two plans under the discount of the participant's original payment
    (`discount`, frozen on their first change), or the full difference after a free registration. An upgrade
    (`amount_due` > 0) goes through the bank and is applied once paid. Anything else is applied at once, and a
    `refund_amount` is paid back by hand by the organisers, who then mark it refunded
    in the admin. Written only through payment.mode_changes.
    """

    class Kind(models.TextChoices):
        UPGRADE = 'upgrade', 'Upgrade (to a dearer plan)'
        DOWNGRADE = 'downgrade', 'Downgrade (to a cheaper or equal plan)'

    class Status(models.TextChoices):
        PENDING = 'pending', 'Waiting for payment'
        COMPLETED = 'completed', 'Applied'
        FAILED = 'failed', 'Payment failed'
        # Paid, but the registration was deleted meanwhile: an organiser must settle it by hand.
        NEEDS_REVIEW = 'review', 'Paid, needs an organiser'

    participant = models.ForeignKey(Participant, on_delete=models.CASCADE, related_name='mode_changes')
    # SET_NULL: the money record outlives a registration an organiser deletes.
    participation = models.ForeignKey(
        Participation, on_delete=models.SET_NULL, null=True, blank=True, related_name='mode_changes'
    )
    event = models.ForeignKey(Event, on_delete=models.PROTECT, related_name='mode_changes')
    from_plan = models.ForeignKey(ParticipationPlan, on_delete=models.PROTECT, related_name='+')
    to_plan = models.ForeignKey(ParticipationPlan, on_delete=models.PROTECT, related_name='+')
    kind = models.CharField(max_length=10, choices=Kind.choices)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)

    # The pricing basis, copied from the registration's first change so later changes price the same way.
    original_payment = models.ForeignKey(
        'PaymentRequest', on_delete=models.PROTECT, null=True, blank=True, related_name='+'
    )
    discount = models.ForeignKey(PaymentDiscount, on_delete=models.PROTECT, null=True, blank=True, related_name='+')
    original_mode_paid = models.PositiveIntegerField(
        help_text='Rial the participant paid for their first mode of attendance (0 for a free registration).'
    )

    # Rial. `mode_amount` is the mode's part, signed: positive is charged, negative credited (never more than was
    # paid). Add-on refunds are in `addon_refunds`; `amount_due` and `refund_amount` are the net, one of them 0.
    mode_amount = models.IntegerField()
    amount_due = models.PositiveIntegerField(default=0)
    refund_amount = models.PositiveIntegerField(default=0)

    order_id = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    # Where the organisers send the refund by hand. Personal data: hidden from Grafana (monitoring/postgres/roles.sql).
    refund_card_number = models.CharField(max_length=16, blank=True)
    refund_iban = models.CharField('refund IBAN (Sheba)', max_length=26, blank=True)
    refund_account_holder = models.CharField(max_length=100, blank=True)
    refunded_at = models.DateTimeField(null=True, blank=True)
    refunded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+'
    )
    refund_reference = models.CharField(
        max_length=100, blank=True, help_text='The bank transfer\'s tracking number, when the refund has been paid.'
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                check=models.Q(amount_due=0) | models.Q(refund_amount=0), name='mode_change_due_or_refund'
            ),
            models.CheckConstraint(
                check=models.Q(refunded_at__isnull=True) | models.Q(refund_amount__gt=0, status='completed'),
                name='mode_change_refunded_only_if_owed',
            ),
        ]

    def __str__(self) -> str:
        return f'{self.participant}: {self.from_plan} → {self.to_plan}'

    @property
    def refund_pending(self) -> bool:
        return self.status == self.Status.COMPLETED and self.refund_amount > 0 and self.refunded_at is None


class ModeChangeAddonRefund(models.Model):
    """Units of an add-on of the plan left behind, refunded with a mode change. A snapshot: the purchase itself is
    deleted when the change is applied, which frees the units for others."""

    mode_change = models.ForeignKey(ModeChange, on_delete=models.CASCADE, related_name='addon_refunds')
    purchase = models.ForeignKey(AddonPurchase, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    addon = models.ForeignKey(PlanAddon, on_delete=models.PROTECT, related_name='+')
    quantity = models.PositiveIntegerField()
    amount = models.PositiveIntegerField(help_text='Rial refunded for these units.')

    def __str__(self) -> str:
        return f'{self.addon} × {self.quantity}: {self.amount} Rial'
