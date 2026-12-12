from rest_framework import serializers

from participant.models import ParticipationPlan, PlanAddon
from payment.models import GroupPaymentRequest, ModeChange, ModeChangeAddonRefund, PaymentRequest
from payment.pricing import OrderLine
from payment.validators import normalize_card_number, normalize_iban

# A sanity bound on one line; the real limit is each add-on's `max_per_participant`.
MAX_ADDON_QUANTITY = 100

# Request bodies (frontend/types/payment.api.type.ts). Unknown keys, such as the `total_price` the frontend sends
# with a price request, are ignored.


def open_plans():
    return ParticipationPlan.objects.select_related('event', 'workshop', 'mode_of_attendance', 'spotplayer_course')


class AddonLineSerializer(serializers.Serializer):
    addon = serializers.PrimaryKeyRelatedField(queryset=PlanAddon.objects.select_related('plan'))
    quantity = serializers.IntegerField(min_value=1, max_value=MAX_ADDON_QUANTITY)


class OrderSerializer(serializers.Serializer):
    """Plans, add-ons, or both: a participant who already holds a plan can come back for its add-ons alone. The
    services check that the basket is not empty."""

    plans = serializers.PrimaryKeyRelatedField(queryset=open_plans(), many=True, required=False, default=list)
    addons = AddonLineSerializer(many=True, required=False, default=list, max_length=50)
    discount_code = serializers.CharField(required=False, allow_blank=True, max_length=50)
    # Optional, so older frontends keep working. Changes nothing about the price (payment.services.resolve_referrer).
    referral_code = serializers.CharField(required=False, allow_blank=True, max_length=20)

    def validate_plans(self, plans):
        return list(dict.fromkeys(plans))

    def validate_addons(self, lines) -> list[OrderLine]:
        """One line per add-on: repeated add-ons have their quantities added up."""
        quantities: dict[int, int] = {}
        addons = {}
        for line in lines:
            addon = line['addon']
            addons[addon.pk] = addon
            quantities[addon.pk] = quantities.get(addon.pk, 0) + line['quantity']
        return [OrderLine(addon=addons[pk], quantity=quantity) for pk, quantity in quantities.items()]


class GroupOrderSerializer(serializers.Serializer):
    plan = serializers.PrimaryKeyRelatedField(queryset=open_plans())
    participant_emails = serializers.ListField(child=serializers.EmailField(), allow_empty=False, max_length=50)
    discount_code = serializers.CharField(required=False, allow_blank=True, max_length=50)


class PaymentStatusSerializer(serializers.ModelSerializer):
    class Meta:
        model = PaymentRequest
        fields = ('id', 'order_id', 'paid')


class GroupPaymentStatusSerializer(serializers.ModelSerializer):
    class Meta:
        model = GroupPaymentRequest
        fields = ('id', 'order_id', 'paid')


def price_response(quote, **extra) -> dict:
    return {'total_price': quote.total, 'calculated_price': quote.payable, **extra}


# --- Mode changes (frontend/types/payment.api.type.ts mirrors these) -----------------------------------------------


class ModeChangeQuoteRequestSerializer(serializers.Serializer):
    # Any mode plan: payment.mode_changes checks it belongs to the participant's edition and is open.
    plan = serializers.PrimaryKeyRelatedField(queryset=open_plans())


class ModeChangeRequestSerializer(ModeChangeQuoteRequestSerializer):
    """The refund fields are required when money comes back, which payment.mode_changes checks: it knows the price."""

    refund_card_number = serializers.CharField(required=False, allow_blank=True, default='', max_length=30)
    refund_iban = serializers.CharField(required=False, allow_blank=True, default='', max_length=40)
    refund_account_holder = serializers.CharField(required=False, allow_blank=True, default='', max_length=100)

    def validate_refund_card_number(self, value: str) -> str:
        return normalize_card_number(value) if value.strip() else ''

    def validate_refund_iban(self, value: str) -> str:
        return normalize_iban(value) if value.strip() else ''


class AddonRefundLineSerializer(serializers.Serializer):
    addon = serializers.IntegerField(source='purchase.addon_id')
    quantity = serializers.IntegerField(source='purchase.quantity')
    amount = serializers.IntegerField()


class ModeChangeQuoteSerializer(serializers.Serializer):
    """The confirmation dialog: what moves where, and the net amount to pay or to get back (Rial)."""

    kind = serializers.CharField()
    from_plan = serializers.IntegerField(source='from_plan.pk')
    to_plan = serializers.IntegerField(source='to_plan.pk')
    amount_due = serializers.IntegerField()
    refund_amount = serializers.IntegerField()
    addon_refunds = AddonRefundLineSerializer(many=True)
    # Nothing to pay: the change is applied as soon as it is requested, so the frontend should ask first.
    applies_immediately = serializers.SerializerMethodField()
    requires_refund_details = serializers.SerializerMethodField()

    def get_applies_immediately(self, quote) -> bool:
        return quote.amount_due == 0

    def get_requires_refund_details(self, quote) -> bool:
        return quote.refund_amount > 0


class ModeChangeAddonRefundSerializer(serializers.ModelSerializer):
    class Meta:
        model = ModeChangeAddonRefund
        fields = ('addon', 'quantity', 'amount')


class ModeChangeSerializer(serializers.ModelSerializer):
    """A change as its participant sees it. The bank details are never sent back, only the card's last four digits."""

    addon_refunds = ModeChangeAddonRefundSerializer(many=True, read_only=True)
    refunded = serializers.SerializerMethodField()
    refund_card_last4 = serializers.SerializerMethodField()

    class Meta:
        model = ModeChange
        fields = (
            'id',
            'kind',
            'status',
            'from_plan',
            'to_plan',
            'amount_due',
            'refund_amount',
            'addon_refunds',
            'refunded',
            'refunded_at',
            'refund_card_last4',
            'created_at',
            'completed_at',
        )

    def get_refunded(self, change) -> bool:
        return change.refunded_at is not None

    def get_refund_card_last4(self, change) -> str:
        return change.refund_card_number[-4:]
