import { httpGet, httpPost, httpPut, isHttpError } from '@/services/http';
import type { LabBrochureResponse } from '@/types/participant.api.type';
import type { LabBrochure } from '@/types/participant.type';

function toLabBrochure(response: LabBrochureResponse): LabBrochure {
  return { labName: response.lab_name, url: response.file };
}

/** The brochure the participant sent for this edition's Lab Lounge, or null when they have not sent one. */
export async function getLabBrochure(eventId: number): Promise<LabBrochure | null> {
  try {
    return toLabBrochure(await httpGet<LabBrochureResponse>(`/lab-lounge/${eventId}/brochure/`, { auth: true }));
  } catch (error) {
    if (isHttpError(error, 404)) return null;
    throw error;
  }
}

export async function uploadLabBrochure(
  eventId: number,
  labName: string,
  file: File,
  replace: boolean,
): Promise<LabBrochure> {
  const body = new FormData();
  body.append('lab_name', labName);
  body.append('file', file);
  const response = replace
    ? await httpPut<LabBrochureResponse>(`/lab-lounge/${eventId}/brochure/`, body, { auth: true })
    : await httpPost<LabBrochureResponse>(`/lab-lounge/${eventId}/brochure/create/`, body, { auth: true });
  return toLabBrochure(response);
}
