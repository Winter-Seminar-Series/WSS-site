from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework.response import Response
from rest_framework.views import APIView

from common.throttling import ScopedRateThrottle
from participant.services import get_participant
from payment import mode_changes, services
from payment.models import ModeChange
from payment.serializers import (
    GroupOrderSerializer,
    GroupPaymentStatusSerializer,
    ModeChangeQuoteRequestSerializer,
    ModeChangeQuoteSerializer,
    ModeChangeRequestSerializer,
    ModeChangeSerializer,
    OrderSerializer,
    PaymentStatusSerializer,
    price_response,
)


@method_decorator(never_cache, name='dispatch')
class CheckoutView(APIView):
    """Signed-in participants only; limited per user so discount codes cannot be enumerated."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'payment'


class PriceView(CheckoutView):
    """`{plans?, addons?: [{addon, quantity}], discount_code?, referral_code?}` →
    `{total_price, calculated_price, referral_applied}` (Rial)."""

    def post(self, request):
        order = OrderSerializer(data=request.data)
        order.is_valid(raise_exception=True)
        data = order.validated_data
        quote, referral_applied = services.quote_order(
            get_participant(request.user),
            data['plans'],
            data.get('discount_code'),
            data['addons'],
            data.get('referral_code'),
        )
        return Response(price_response(quote, referral_applied=referral_applied))


class CreatePaymentView(CheckoutView):
    """`{plans?, addons?: [{addon, quantity}], discount_code?, referral_code?}` → `{redirect_url}`: the bank, or the
    dashboard when nothing is due."""

    def post(self, request):
        order = OrderSerializer(data=request.data)
        order.is_valid(raise_exception=True)
        data = order.validated_data
        redirect_url = services.create_payment(
            get_participant(request.user),
            data['plans'],
            data.get('discount_code'),
            data['addons'],
            data.get('referral_code'),
        )
        return Response({'redirect_url': redirect_url}, status=201)


class VerifyPaymentView(APIView):
    """`{id, order_id, paid}`. Idempotent: the frontend's /callback calls it every time the payer lands there."""

    def get(self, request, pk: int):
        payment = services.verify_payment(get_participant(request.user), pk)
        return Response(PaymentStatusSerializer(payment).data)


class GroupPriceView(CheckoutView):
    def post(self, request):
        order = GroupOrderSerializer(data=request.data)
        order.is_valid(raise_exception=True)
        participants = services.resolve_group(get_participant(request.user), order.validated_data['participant_emails'])
        quote = services.quote_group(
            order.validated_data['plan'], participants, order.validated_data.get('discount_code')
        )
        return Response(price_response(quote))


class CreateGroupPaymentView(CheckoutView):
    def post(self, request):
        order = GroupOrderSerializer(data=request.data)
        order.is_valid(raise_exception=True)
        payer = get_participant(request.user)
        participants = services.resolve_group(payer, order.validated_data['participant_emails'])
        redirect_url = services.create_group_payment(
            payer, order.validated_data['plan'], participants, order.validated_data.get('discount_code')
        )
        return Response({'redirect_url': redirect_url}, status=201)


class VerifyGroupPaymentView(APIView):
    def get(self, request, pk: int):
        payment = services.verify_group_payment(get_participant(request.user), pk)
        return Response(GroupPaymentStatusSerializer(payment).data)


# --- Changing the mode of attendance -------------------------------------------------------------------------------


class ModeChangeQuoteView(CheckoutView):
    """`{plan}` → the price of moving the participant's registration in `<event_id>` to that mode of attendance."""

    def post(self, request, event_id: int):
        body = ModeChangeQuoteRequestSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        quote = mode_changes.quote_mode_change(get_participant(request.user), event_id, body.validated_data['plan'])
        return Response(ModeChangeQuoteSerializer(quote).data)


class ModeChangeView(CheckoutView):
    """GET: the participant's changes in `<event_id>`, newest first (with each refund's state).

    POST `{plan, refund_card_number?, refund_iban?, refund_account_holder?}` → 201 `{change, redirect_url}`. With money
    due, `redirect_url` is the bank and the change applies after `verify/mode-change/<id>/`; otherwise it is null and the
    change has already been applied (the frontend asks the participant to confirm first). When money comes back, the bank
    details are required (400 `refund_details_required`). 403 `mode_change_disabled` when the current plan does not allow
    this upgrade or downgrade, `mode_change_closed` once the edition has started; 409 `mode_change_pending` while an
    earlier payment is unsettled.
    """

    def get_throttles(self):
        return super().get_throttles() if self.request.method == 'POST' else []

    def get(self, request, event_id: int):
        changes = (
            ModeChange.objects.filter(participant__user=request.user, event_id=event_id)
            .prefetch_related('addon_refunds')
            .order_by('-created_at', '-pk')
        )
        return Response(ModeChangeSerializer(changes, many=True).data)

    def post(self, request, event_id: int):
        body = ModeChangeRequestSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        change, redirect_url = mode_changes.request_mode_change(
            get_participant(request.user),
            event_id,
            data['plan'],
            refund=mode_changes.RefundDetails(
                card_number=data['refund_card_number'],
                iban=data['refund_iban'],
                account_holder=data['refund_account_holder'].strip(),
            ),
        )
        return Response({'change': ModeChangeSerializer(change).data, 'redirect_url': redirect_url}, status=201)


class VerifyModeChangeView(APIView):
    """Idempotent: the frontend's /callback/mode-change/<id> calls it every time the participant lands there."""

    def get(self, request, pk: int):
        change = mode_changes.verify_mode_change(get_participant(request.user), pk)
        return Response(ModeChangeSerializer(change).data)
