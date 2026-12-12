"""Record what paid orders that predate the price snapshot really paid for their mode of attendance and add-ons.

    python manage.py snapshot_payment_prices --event 11            # one edition
    python manage.py snapshot_payment_prices --event 11 --dry-run  # report, change nothing

Run it once after deploying the migration, before anyone changes a price: mode changes (payment.mode_changes) refund
and charge from these amounts. For each paid order without a snapshot, the split comes from today's prices
(pricing.allocate). When the order reached the bank, the total is checked against what the payment service charged.
If prices or discount codes changed since, the difference goes to the discounted items, because workshops and
non-discountable add-ons were paid in full, and the order is reported (pricing.scale). Orders that cost
nothing never reached the bank and are recorded as free.

Safe to re-run: it only fills empty snapshots, each order in its own transaction with a conditional UPDATE.
"""

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from common.exceptions import UpstreamError
from participant.models import ParticipationPlan
from payment import pricing
from payment.gateway import PaymentGateway
from payment.models import PaymentRequest, PaymentRequestAddon, PaymentStatus


class Command(BaseCommand):
    help = 'Record the prices that existing paid orders really paid.'

    def add_arguments(self, parser):
        parser.add_argument('--event', type=int, required=True, help='The edition (Event id) whose orders to fill.')
        parser.add_argument('--dry-run', action='store_true', help='Only report what would be recorded.')

    def handle(self, *args, event, dry_run, **options):
        payments = (
            PaymentRequest.objects.filter(status=PaymentStatus.PAID, mode_paid__isnull=True)
            .filter(plans__event_id=event)
            .distinct()
            .select_related('discount')
            .prefetch_related('plans', 'addon_lines__addon')
            .order_by('pk')
        )
        gateway = PaymentGateway()
        counts = {'recorded': 0, 'rescaled': 0, 'failed': 0}
        for payment in payments:
            try:
                rescaled = self._snapshot(payment, gateway, dry_run)
            except UpstreamError:
                counts['failed'] += 1
                self.stderr.write(f'Order {payment.pk}: the payment service did not answer; left for the next run.')
                continue
            counts['recorded'] += 1
            counts['rescaled'] += rescaled

        verb = 'would record' if dry_run else 'recorded'
        self.stdout.write(
            self.style.SUCCESS(
                f'Done: {verb} {counts["recorded"]} order(s), {counts["rescaled"]} rescaled to the amount the bank '
                f'charged, {counts["failed"]} failed.'
            )
        )
        if counts['failed']:
            raise CommandError(f'{counts["failed"]} order(s) could not be checked; run the command again.')

    def _snapshot(self, payment: PaymentRequest, gateway: PaymentGateway, dry_run: bool) -> bool:
        plans = list(payment.plans.all())
        lines = list(payment.addon_lines.all())
        allocation = pricing.allocate(plans, payment.discount, lines)
        workshops = sum(plan.price for plan in plans if plan.kind == ParticipationPlan.KIND_WORKSHOP)
        expected = allocation.mode + sum(allocation.addons.values()) + workshops
        actual = gateway.paid_amount(payment.order_id) if payment.order_id else 0
        rescaled = actual != expected
        if rescaled:
            full_price = [line.addon_id for line in lines if not line.addon.discountable]
            allocation = pricing.scale(allocation, workshops, actual, full_price)
            self.stdout.write(
                f'Order {payment.pk}: today\'s prices give {expected} Rial but the bank charged {actual}; rescaled.'
            )
        if dry_run:
            return rescaled
        with transaction.atomic():
            if PaymentRequest.objects.filter(pk=payment.pk, mode_paid__isnull=True).update(mode_paid=allocation.mode):
                for line in lines:
                    PaymentRequestAddon.objects.filter(pk=line.pk, paid__isnull=True).update(
                        paid=allocation.addons[line.addon_id]
                    )
        return rescaled
