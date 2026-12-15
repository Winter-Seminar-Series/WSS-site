'use server';

import { revalidatePath } from 'next/cache';

import { deleteCv, uploadCv } from '@/api/cv.api';
import { uploadLabBrochure } from '@/api/lab-lounge.api';
import { savePosterBallot, uploadPoster } from '@/api/poster-session.api';
import { getStreamLink } from '@/api/stream.api';
import { MAX_CV_BYTES, REGISTRATION } from '@/lib/dashboard';
import { CURRENT_EDITION } from '@/lib/editions';
import { errorMessage, formError, formValues } from '@/lib/form';
import type { FormState } from '@/lib/form';
import type { ActionResult } from '@/types/participant.type';

const MAX_POSTER_BYTES = 10 * 1024 * 1024;

export async function streamLinkAction(eventId: number): Promise<ActionResult<string>> {
  if (!Number.isInteger(eventId) || eventId <= 0) return { ok: false, error: 'Unknown stream.' };
  try {
    return { ok: true, data: await getStreamLink(eventId) };
  } catch (error) {
    return { ok: false, error: errorMessage(error) };
  }
}

const LAB_NAME_MAX_LENGTH = 200;
/** Mirrors the API's PosterSessionImage.title. */
const POSTER_TITLE_MAX_LENGTH = 300;

type PdfCheck = { file: File } | { error: string };

/** The checks the API repeats, so a wrong file fails before it is uploaded. */
async function checkPdf(value: FormDataEntryValue | null, label: string): Promise<PdfCheck> {
  if (!(value instanceof File) || value.size === 0) return { error: 'Choose a PDF to upload.' };
  if (value.type !== 'application/pdf') return { error: `${label} must be PDF files.` };
  if (value.size > MAX_POSTER_BYTES) return { error: `${label} must be 10MB or smaller.` };
  if (new TextDecoder().decode(await value.slice(0, 4).arrayBuffer()) !== '%PDF')
    return { error: 'Choose a valid PDF file.' };
  return { file: value };
}

const invalidFile = (message: string, formData?: FormData): FormState => ({
  error: message,
  fieldErrors: { file: [message] },
  ...(formData ? { values: formValues(formData) } : {}),
});

export async function uploadPosterAction(_state: FormState, formData: FormData): Promise<FormState> {
  if (!REGISTRATION.posterUploadVisible || !REGISTRATION.posterSubmissionOpen)
    return invalidFile('The poster submission deadline has passed.');
  const title = String(formData.get('title') ?? '').trim();
  if (!title || title.length > POSTER_TITLE_MAX_LENGTH) {
    const message = title
      ? `Keep the title under ${POSTER_TITLE_MAX_LENGTH} characters.`
      : 'Enter your poster’s title.';
    return { error: message, fieldErrors: { title: [message] }, values: formValues(formData) };
  }
  const checked = await checkPdf(formData.get('file'), 'Posters');
  if ('error' in checked) return invalidFile(checked.error, formData);

  try {
    await uploadPoster(CURRENT_EDITION.eventId, title, checked.file, formData.get('replace') === 'true');
  } catch (error) {
    return formError(error, formData);
  }
  revalidatePath('/dashboard/poster');
  return { success: 'Poster uploaded.' };
}

export async function uploadLabBrochureAction(_state: FormState, formData: FormData): Promise<FormState> {
  if (!REGISTRATION.labBrochureVisible || !REGISTRATION.labBrochureSubmissionOpen)
    return { error: 'Lab Lounge brochures are not being collected.' };
  const labName = String(formData.get('labName') ?? '').trim();
  if (!labName) {
    const message = 'Enter the name of your lab.';
    return { error: message, fieldErrors: { labName: [message] }, values: formValues(formData) };
  }
  if (labName.length > LAB_NAME_MAX_LENGTH) {
    const message = `Keep the lab name under ${LAB_NAME_MAX_LENGTH} characters.`;
    return { error: message, fieldErrors: { labName: [message] }, values: formValues(formData) };
  }
  const checked = await checkPdf(formData.get('file'), 'Brochures');
  if ('error' in checked) return invalidFile(checked.error, formData);

  try {
    await uploadLabBrochure(CURRENT_EDITION.eventId, labName, checked.file, formData.get('replace') === 'true');
  } catch (error) {
    return formError(error, formData);
  }
  revalidatePath('/dashboard/lab-lounge');
  return { success: 'Brochure uploaded.' };
}

/** Mirrors the API's POSTER_VOTES_PER_VOTER. */
const MAX_POSTER_VOTES = 3;

/** Replaces the participant's poster votes with the checked `posters`; none checked withdraws them all. */
export async function savePosterVotesAction(_state: FormState, formData: FormData): Promise<FormState> {
  const ids = formData.getAll('posters').map(Number);
  if (ids.some((id) => !Number.isInteger(id) || id <= 0)) return { error: 'Choose posters from the list.' };
  const unique = [...new Set(ids)];
  if (unique.length > MAX_POSTER_VOTES) return { error: `Choose at most ${MAX_POSTER_VOTES} posters.` };

  try {
    await savePosterBallot(CURRENT_EDITION.eventId, unique);
  } catch (error) {
    return formError(error);
  }
  revalidatePath('/dashboard/poster');
  if (unique.length === 0) return { success: 'Your votes have been withdrawn.' };
  return { success: `Your ${unique.length === 1 ? 'vote has' : `${unique.length} votes have`} been saved.` };
}

/**
 * The CV tab's one action, so its forms share one result and only the latest message shows. `intent=delete` withdraws
 * the CV; anything else uploads or replaces it. The edition is always the current one: a CV belongs to the edition it
 * was sent to and is never reused.
 */
export async function cvAction(_state: FormState, formData: FormData): Promise<FormState> {
  return formData.get('intent') === 'delete' ? removeCv() : saveCv(formData);
}

async function saveCv(formData: FormData): Promise<FormState> {
  const file = formData.get('file');
  const invalid = (message: string): FormState => ({ error: message, fieldErrors: { file: [message] } });
  if (!(file instanceof File) || file.size === 0) return invalid('Choose a PDF to upload.');
  // The extension is what the API checks; some browsers send no type for a PDF.
  if (!file.name.toLowerCase().endsWith('.pdf')) return invalid('Your CV must be a PDF file.');
  if (file.size > MAX_CV_BYTES) return invalid('Your CV must be 5 MB or smaller.');
  if (new TextDecoder().decode(await file.slice(0, 5).arrayBuffer()) !== '%PDF-')
    return invalid('Choose a valid PDF file.');

  try {
    await uploadCv(CURRENT_EDITION.eventId, file);
  } catch (error) {
    return formError(error);
  }
  revalidatePath('/dashboard/cv');
  return { success: 'Your CV has been saved.' };
}

async function removeCv(): Promise<FormState> {
  try {
    await deleteCv(CURRENT_EDITION.eventId);
  } catch (error) {
    return { error: errorMessage(error) };
  }
  revalidatePath('/dashboard/cv');
  return { success: 'Your CV has been removed.' };
}
