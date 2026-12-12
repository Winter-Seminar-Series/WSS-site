import codecs
import csv

from django import forms
from django.conf import settings
from django.contrib import admin, messages
from django.contrib.admin import helpers
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.urls import path

from core.admin import ExportCSVMixin
from core.models import Event
from payment.mode_changes import mark_refunded
from payment.models import (
    ModeChange,
    ModeChangeAddonRefund,
    PaymentDiscount,
    PaymentReminder,
    PaymentRequest,
    PaymentRequestAddon,
)
from payment.reminders import prepare_reminders, send_in_background


def latest_edition() -> Event | None:
    return Event.objects.order_by('-order').first()


class CsvImportForm(forms.Form):
    csv_file = forms.FileField()

class DiscountAvailabilityFilter(admin.SimpleListFilter):
    title = 'availability'
    parameter_name = 'available'

    def lookups(self, request, model_admin):
        return (('yes', 'Has uses left'), ('no', 'Used up'))

    def queryset(self, request, queryset):
        # Mirrors PaymentDiscount.is_available: -1 is unlimited.
        available = Q(count=PaymentDiscount.UNLIMITED) | Q(count__gt=0)
        if self.value() == 'yes':
            return queryset.filter(available)
        if self.value() == 'no':
            return queryset.exclude(available)
        return queryset


class PaymentDiscountAdmin(ExportCSVMixin, admin.ModelAdmin):
    search_fields = ('code',)
    list_display = ('code', 'event', 'percentage', 'amount', 'count')
    list_filter = ('event', DiscountAvailabilityFilter, 'percentage')
    list_select_related = ('event',)
    actions = ["export_as_csv"]

    change_list_template = "discount_changelist.html"

    def import_from_csv(self, request):
        if request.method == 'POST':
            # Header row: code,percentage,amount,count and optionally event (an Event id; default the latest edition).
            reader = csv.DictReader(codecs.iterdecode(request.FILES["csv_file"], 'utf-8-sig'))
            created, skipped, line = [], [], 1
            try:
                with transaction.atomic():
                    for line, row in enumerate(reader, start=2):
                        row = {key.strip().lower(): (value or '').strip() for key, value in row.items() if key}
                        if not row.get('code'):
                            continue
                        event = Event.objects.get(pk=row['event']) if row.get('event') else latest_edition()
                        _, is_new = PaymentDiscount.objects.get_or_create(
                            code=row['code'],
                            defaults={
                                'event': event,
                                'percentage': row.get('percentage') or 0,
                                'amount': row.get('amount') or 0,
                                'count': row.get('count') or PaymentDiscount.UNLIMITED,
                            },
                        )
                        (created if is_new else skipped).append(row['code'])
            except Exception as error:  # Nothing is saved; tell the admin which line is wrong instead of a 500.
                self.message_user(request, f'Import failed at line {line}: {error!r}. Nothing was imported.', messages.ERROR)
                return redirect("..")
            summary = f'Created {len(created)} code(s).'
            if skipped:
                summary += f' Skipped {len(skipped)} that already exist: {", ".join(skipped)}.'
            self.message_user(request, summary)
            return redirect("..")
        form = CsvImportForm()
        payload = {"form": form}
        return render(
            request, "csv_form.html", payload
        )

    def get_urls(self):
        urls = super().get_urls()
        my_urls = [
            path('import-csv/', self.import_from_csv),
        ]
        return my_urls + urls

admin.site.register(PaymentDiscount, PaymentDiscountAdmin)

class DiscountCodesImportForm(forms.Form):
    file = forms.FileField()

class PaymentRequestAddonInline(admin.TabularInline):
    """Read-only: what was ordered is part of the payment's record."""

    model = PaymentRequestAddon
    extra = 0
    can_delete = False
    readonly_fields = ('addon', 'quantity', 'paid')

    def has_add_permission(self, request, obj=None):
        return False


class EventFilter(admin.SimpleListFilter):
    """A payment's edition is its plans' (or, for an add-ons-only payment, its add-ons' plans'), newest first."""

    title = 'event'
    parameter_name = 'event'

    def lookups(self, request, model_admin):
        return [(event.pk, str(event)) for event in Event.objects.order_by('-order')]

    def queryset(self, request, queryset):
        if self.value() is None:
            return queryset
        in_event = PaymentRequest.objects.filter(
            Q(plans__event_id=self.value()) | Q(addon_lines__addon__plan__event_id=self.value())
        )
        return queryset.filter(pk__in=in_event.values('pk'))


class ReferredFilter(admin.SimpleListFilter):
    title = 'referral'
    parameter_name = 'referred'

    def lookups(self, request, model_admin):
        return (('yes', 'With a referral code'), ('no', 'Without'))

    def queryset(self, request, queryset):
        if self.value() == 'yes':
            return queryset.filter(referrer__isnull=False)
        if self.value() == 'no':
            return queryset.filter(referrer__isnull=True)
        return queryset


class PaymentRequestAdmin(ExportCSVMixin, admin.ModelAdmin):
    list_display = ('participant', 'timestamp', 'status', 'discount_code', 'order_id', 'base_price', 'paid_price')
    list_select_related = ('participant__user', 'participant__info', 'discount')
    list_filter = (EventFilter, 'status', 'discount__code', ReferredFilter)
    search_fields = (
        'participant__user__email',
        'participant__info__first_name',
        'participant__info__last_name',
        'participant__info__phone_number',
        'order_id',
        'discount__code',
        'referrer__referral_code',
    )
    # A <select> of every participant (each label reads its profile) cost ~6,400 queries per change page.
    raw_id_fields = ('participant', 'discount', 'referrer')
    readonly_fields = ('mode_paid',)
    inlines = (PaymentRequestAddonInline,)

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related('plans', 'addon_lines__addon')
    actions = ["export_as_csv", "calculate_discount_usage", "send_payment_reminders"]
    change_list_template = "payment_request_changelist.html"

    def base_price(self, obj):
        return obj.get_price()[0]
    
    def paid_price(self, obj):
        return obj.get_price()[1]
    
    def discount_code(self, obj):
        return obj.discount.code if obj.discount is not None else None

    def calculate_discount_usage(self, request, queryset):
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename=discount_usage.csv'
        writer = csv.writer(response)

        headers = [
            'Discount Code',
            'Event',
            'Total Usage',
            'Successful Payments'
        ]
        writer.writerow(headers)

        discount_codes = PaymentDiscount.objects.filter(
            paymentrequest__in=queryset
        ).distinct()

        for discount in discount_codes:
            total_usage = queryset.filter(discount=discount).count()
            
            successful_payments = queryset.filter(
                discount=discount,
                paid=True
            ).count()

            row = [
                discount.code,
                str(discount.event) if discount.event else 'No Event',
                total_usage,
                successful_payments
            ]
            writer.writerow(row)

        return response

    calculate_discount_usage.short_description = "Calculate Discount Code Usage"

    @admin.action(description='Send payment reminders (pending or failed)', permissions=['change'])
    def send_payment_reminders(self, request, queryset):
        batch = prepare_reminders(queryset)
        if batch.reminders:
            transaction.on_commit(lambda: send_in_background(batch.reminders))
        skipped = []
        if batch.at_limit:
            skipped.append(f'{batch.at_limit} already had {settings.PAYMENT_REMINDER_MAX} reminder(s)')
        if batch.too_soon:
            skipped.append(
                f'{batch.too_soon} had a reminder in the last {settings.PAYMENT_REMINDER_INTERVAL_HOURS} hours'
            )
        if batch.registered:
            skipped.append(f'{batch.registered} already registered or paid for that edition')
        if batch.paying_now:
            skipped.append(f'{batch.paying_now} have a payment under way (pending, under 30 minutes old)')
        if batch.nothing_to_buy:
            skipped.append(f'{batch.nothing_to_buy} chose only plans that are now closed or full')
        summary = f'Sending {len(batch.reminders)} reminder email(s) in the background.'
        if skipped:
            summary += ' Skipped people: ' + '; '.join(skipped) + '.'
        self.message_user(request, summary, messages.SUCCESS if batch.reminders else messages.WARNING)

    def import_discount_codes(self, request):
        if request.method == 'POST':
            file = request.FILES["file"]
            content = file.read().decode('utf-8')
            discount_codes = [code.strip() for code in content.split('\n') if code.strip()]
            
            response = HttpResponse(content_type='text/csv')
            response['Content-Disposition'] = 'attachment; filename=discount_usage_report.csv'
            writer = csv.writer(response)

            headers = [
                'Discount Code',
                'Event',
                'Total Usage',
                'Successful Payments'
            ]
            writer.writerow(headers)

            for code in discount_codes:
                try:
                    discount = PaymentDiscount.objects.get(code=code)
                    total_usage = PaymentRequest.objects.filter(discount=discount).count()
                    successful_payments = PaymentRequest.objects.filter(
                        discount=discount,
                        paid=True
                    ).count()

                    row = [
                        discount.code,
                        str(discount.event) if discount.event else 'No Event',
                        total_usage,
                        successful_payments
                    ]
                    writer.writerow(row)
                except PaymentDiscount.DoesNotExist:
                    row = [code, 'Not Found', 0, 0]
                    writer.writerow(row)

            return response

        form = DiscountCodesImportForm()
        payload = {"form": form}
        return render(
            request, "csv_form.html", payload
        )

    def get_urls(self):
        urls = super().get_urls()
        my_urls = [
            path('import-discount-codes/', self.import_discount_codes),
        ]
        return my_urls + urls

admin.site.register(PaymentRequest, PaymentRequestAdmin)


@admin.register(PaymentReminder)
class PaymentReminderAdmin(admin.ModelAdmin):
    """How many reminders each person (on their oldest account) has had per edition. Lower a count to allow another."""

    list_display = ('participant', 'event', 'count', 'last_sent_at')
    list_select_related = ('participant__user', 'participant__info', 'event')
    list_filter = ('event',)
    search_fields = ('participant__user__email',)
    readonly_fields = ('participant', 'event', 'last_sent_at')

    def has_add_permission(self, request):
        return False


class RefundStateFilter(admin.SimpleListFilter):
    title = 'refund'
    parameter_name = 'refund'

    def lookups(self, request, model_admin):
        return (('owed', 'Owed, not paid yet'), ('paid', 'Paid'), ('none', 'Nothing to refund'))

    def queryset(self, request, queryset):
        owed = Q(status=ModeChange.Status.COMPLETED, refund_amount__gt=0)
        if self.value() == 'owed':
            return queryset.filter(owed, refunded_at__isnull=True)
        if self.value() == 'paid':
            return queryset.filter(refunded_at__isnull=False)
        if self.value() == 'none':
            return queryset.filter(refund_amount=0)
        return queryset


class ModeChangeAddonRefundInline(admin.TabularInline):
    model = ModeChangeAddonRefund
    extra = 0
    can_delete = False
    readonly_fields = ('addon', 'quantity', 'amount')
    fields = readonly_fields

    def has_add_permission(self, request, obj=None):
        return False


class MarkRefundedForm(forms.Form):
    reference = forms.CharField(
        max_length=100, required=False, help_text="The bank transfer's tracking number (optional)."
    )


@admin.register(ModeChange)
class ModeChangeAdmin(admin.ModelAdmin):
    """Mode-of-attendance changes. Everything about the change is a money record and read-only; organisers only
    record that a refund was paid by hand (the action, or the refund fields of one change)."""

    list_display = (
        'participant',
        'event',
        'from_plan',
        'to_plan',
        'kind',
        'status',
        'amount_due',
        'refund_amount',
        'refund_state',
        'created_at',
    )
    list_select_related = (
        'participant__user',
        'participant__info',
        'event',
        'from_plan__event',
        'from_plan__mode_of_attendance',
        'from_plan__workshop',
        'to_plan__event',
        'to_plan__mode_of_attendance',
        'to_plan__workshop',
    )
    list_filter = ('event', 'kind', 'status', RefundStateFilter)
    search_fields = (
        'participant__user__email',
        'participant__info__first_name',
        'participant__info__last_name',
        'order_id',
        'refund_reference',
    )
    inlines = (ModeChangeAddonRefundInline,)
    actions = ('mark_refund_paid',)
    readonly_fields = (
        'participant',
        'participation',
        'event',
        'from_plan',
        'to_plan',
        'kind',
        'status',
        'original_payment',
        'discount',
        'original_mode_paid',
        'mode_amount',
        'amount_due',
        'refund_amount',
        'order_id',
        'created_at',
        'completed_at',
        'refunded_at',
        'refunded_by',
    )
    fieldsets = (
        (None, {'fields': ('participant', 'participation', 'event', 'from_plan', 'to_plan', 'kind', 'status')}),
        (
            'Price (Rial)',
            {'fields': ('original_payment', 'discount', 'original_mode_paid', 'mode_amount', 'amount_due', 'refund_amount')},
        ),
        ('Bank payment', {'fields': ('order_id', 'created_at', 'completed_at')}),
        (
            'Refund, paid by hand',
            {
                'fields': (
                    'refund_card_number',
                    'refund_iban',
                    'refund_account_holder',
                    'refund_reference',
                    'refunded_at',
                    'refunded_by',
                ),
                'description': 'Pay the refund amount to this card or IBAN, then use the "Mark refund as paid" action.',
            },
        ),
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description='Refund')
    def refund_state(self, obj):
        if obj.refunded_at:
            return 'Paid'
        return 'Owed' if obj.refund_pending else '—'

    @admin.action(description='Mark refund as paid (by hand)', permissions=['change'])
    def mark_refund_paid(self, request, queryset):
        if 'apply' in request.POST:
            form = MarkRefundedForm(request.POST)
            if form.is_valid():
                marked = mark_refunded(queryset, by=request.user, reference=form.cleaned_data['reference'])
                skipped = queryset.count() - marked
                summary = f'Marked {marked} refund(s) as paid.'
                if skipped:
                    summary += f' Skipped {skipped} that owe nothing or were already marked.'
                self.message_user(request, summary, messages.SUCCESS if marked else messages.WARNING)
                return None
        else:
            form = MarkRefundedForm()
        return render(
            request,
            'mode_change_mark_refunded.html',
            {
                **self.admin_site.each_context(request),
                'title': 'Mark refunds as paid',
                'changes': queryset,
                'form': form,
                'opts': self.model._meta,
                'action_checkbox_name': helpers.ACTION_CHECKBOX_NAME,
            },
        )
