import { CURRENT_EDITION } from '@/lib/editions';
import { httpGet, isHttpError } from '@/services/http';
import type { IdCardResponse } from '@/types/participant.api.type';
import type { IdCard } from '@/types/participant.type';

/** The participant's ID card for the current edition, or `null` when they are not registered in person. */
export async function getIdCard(): Promise<IdCard | null> {
  try {
    const response = await httpGet<IdCardResponse>(`/id-card/${CURRENT_EDITION.eventId}/`, { auth: true });
    return {
      participantId: response.participant_id,
      name: `${response.first_name} ${response.last_name}`.trim(),
    };
  } catch (error) {
    // Signed out: let withAuth send them to the login page.
    if (isHttpError(error, 401)) throw error;
    // 404 is `no_in_person_registration` (or a backend from before ID cards). Any other failure hides the card too:
    // it sits on the Profile tab, which everyone lands on, and must never take the profile form down with it.
    return null;
  }
}
