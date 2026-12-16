import { toIsoDateTime } from '@/lib/dates';
import { VENUE } from '@/lib/site';

/** Shows the timeline's "Add to Google Calendar" buttons. Off hides every one of them. */
export const CALENDAR_BUTTONS_VISIBLE = true;

const GOOGLE_CALENDAR_URL = 'https://calendar.google.com/calendar/render';

export const VENUE_ADDRESS = `${VENUE.name}, ${VENUE.street}, ${VENUE.city}, ${VENUE.country}`;

export interface CalendarEvent {
  title: string;
  /** `YYYY-MM-DD`, Tehran. */
  date: string;
  /** `HH:MM` or `HH:MM:SS`, Tehran. */
  start: string;
  end: string;
  details?: string;
  location?: string;
}

/**
 * A Tehran wall-clock time as Google's UTC form, `20261217T043000Z`. Sent in UTC rather than as a local time with
 * `ctz`, so the event lands at the right moment whatever the visitor's own calendar timezone is.
 */
function googleTime(date: string, time: string): string {
  const [hours = '0', minutes = '0'] = time.split(':');
  const iso = toIsoDateTime(date, `${hours.padStart(2, '0')}:${minutes.padStart(2, '0')}:00`);
  return new Date(iso).toISOString().replace(/[-:]|\.\d{3}/g, '');
}

/** A link that opens Google Calendar's "new event" form, filled in with `event`. */
export function googleCalendarUrl({ title, date, start, end, details, location }: CalendarEvent): string {
  const params = new URLSearchParams({
    action: 'TEMPLATE',
    text: title,
    dates: `${googleTime(date, start)}/${googleTime(date, end)}`,
  });
  if (details) params.set('details', details);
  if (location) params.set('location', location);
  return `${GOOGLE_CALENDAR_URL}?${params.toString()}`;
}
