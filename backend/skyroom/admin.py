import datetime

from django import forms
from django.contrib import admin
from django.db.models import Q
from django.utils import timezone

from skyroom.models import EVENT_TIMEZONE, SkyroomEvent, SkyroomRoom

admin.site.register(SkyroomRoom)


class SkyroomEventForm(forms.ModelForm):
    class Meta:
        model = SkyroomEvent
        fields = ('sub_event', 'workshop_session', 'room', 'plans', 'start_tolerance', 'end_tolerance')

    def clean(self):
        cleaned = super().clean()
        sub_event = cleaned.get('sub_event')
        workshop_session = cleaned.get('workshop_session')
        if bool(sub_event) == bool(workshop_session):
            raise forms.ValidationError('Choose either a sub-event or a workshop session to stream, not both.')

        stream = SkyroomEvent(
            pk=self.instance.pk,
            sub_event=sub_event,
            workshop_session=workshop_session,
            room=cleaned.get('room'),
        )
        self._check_plans(stream, cleaned.get('plans'))
        if stream.room is not None:
            self._check_room_is_free(stream)
        return cleaned

    def _check_plans(self, stream, plans):
        if not plans:
            return
        if stream.sub_event is not None:
            wrong = [plan for plan in plans if plan.event_id != stream.sub_event.event_id]
            if wrong:
                self.add_error('plans', f'These plans belong to another edition: {", ".join(map(str, wrong))}.')
        else:
            wrong = [plan for plan in plans if plan.workshop_id != stream.workshop_session.workshop_id]
            if wrong:
                self.add_error('plans', f'These plans are not for this workshop: {", ".join(map(str, wrong))}.')

    def _check_room_is_free(self, stream):
        """Two sessions that overlap in time cannot share a room."""
        day = stream.session.date
        nearby_days = [day - datetime.timedelta(days=1), day, day + datetime.timedelta(days=1)]
        others = (
            SkyroomEvent.objects.with_sessions()
            .filter(room=stream.room)
            .filter(Q(sub_event__date__in=nearby_days) | Q(workshop_session__date__in=nearby_days))
            .exclude(pk=stream.pk)
        )
        for other in others:
            if other.starts_at < stream.ends_at and stream.starts_at < other.ends_at:
                start = timezone.localtime(other.starts_at, EVENT_TIMEZONE)
                self.add_error(
                    'room',
                    f'{stream.room} is already used by “{other.title}” at {start:%Y-%m-%d %H:%M} (Tehran).',
                )
                return


@admin.register(SkyroomEvent)
class SkyroomEventAdmin(admin.ModelAdmin):
    form = SkyroomEventForm
    list_display = ('title', 'kind', 'room', 'starts', 'ends', 'start_tolerance', 'end_tolerance')
    list_filter = ('plans__event', 'room')
    search_fields = ('sub_event__name', 'workshop_session__name', 'workshop_session__workshop__name')
    autocomplete_fields = ('sub_event',)
    filter_horizontal = ('plans',)

    def get_queryset(self, request):
        return super().get_queryset(request).with_sessions().distinct()

    @admin.display(description='Starts (Tehran)')
    def starts(self, obj):
        return f'{timezone.localtime(obj.starts_at, EVENT_TIMEZONE):%Y-%m-%d %H:%M}'

    @admin.display(description='Ends (Tehran)')
    def ends(self, obj):
        return f'{timezone.localtime(obj.ends_at, EVENT_TIMEZONE):%Y-%m-%d %H:%M}'
