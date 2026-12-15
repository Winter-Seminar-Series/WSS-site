import { httpGet, httpPost, httpPut, isHttpError } from '@/services/http';
import type { AcceptedPosterResponse, PosterBallotResponse, PosterImageResponse } from '@/types/participant.api.type';
import type { AcceptedPoster, PosterBallot, PosterSubmission, PosterVotingStatus } from '@/types/participant.type';

/** The participant's submitted poster for this edition, or null when they have not submitted one. */
export async function getPosterSubmission(eventId: number): Promise<PosterSubmission | null> {
  try {
    const { image, title } = await httpGet<PosterImageResponse>(`/poster-session/${eventId}/image/`, { auth: true });
    return image ? { url: image, title: title ?? '' } : null;
  } catch (error) {
    if (isHttpError(error, 404)) return null;
    throw error;
  }
}

export function uploadPoster(
  eventId: number,
  title: string,
  file: File,
  replace: boolean,
): Promise<PosterImageResponse> {
  const body = new FormData();
  body.append('title', title);
  body.append('image', file);
  return replace
    ? httpPut<PosterImageResponse>(`/poster-session/${eventId}/image/`, body, { auth: true })
    : httpPost<PosterImageResponse>(`/poster-session/${eventId}/image/create/`, body, { auth: true });
}

/** Thrown by the API to signed-in accounts without a registration in the edition. */
const isNotRegistered = (error: unknown): boolean => isHttpError(error, 403) && error.code === 'not_registered';

/** The edition's accepted posters, or null when the participant is not registered in it and may not see them. */
export async function getAcceptedPosters(eventId: number): Promise<AcceptedPoster[] | null> {
  try {
    const posters = await httpGet<AcceptedPosterResponse[]>(`/poster-session/${eventId}/posters/`, { auth: true });
    return posters.map((poster) => ({
      id: poster.id,
      title: poster.title ?? '',
      authorName: poster.author_name,
      url: poster.image,
    }));
  } catch (error) {
    if (isNotRegistered(error)) return null;
    throw error;
  }
}

function votingStatus(opensAt: string | null, closesAt: string | null, now: number): PosterVotingStatus {
  if (!opensAt || !closesAt) return 'none';
  if (now < Date.parse(opensAt)) return 'upcoming';
  return now < Date.parse(closesAt) ? 'open' : 'closed';
}

function toBallot(response: PosterBallotResponse): PosterBallot {
  return {
    posters: response.posters,
    canVote: response.can_vote,
    maxVotes: response.max_votes,
    // Decided on the server for this render; the API checks the window again on every vote.
    status: votingStatus(response.voting_opens_at, response.voting_closes_at, Date.now()),
    opensAt: response.voting_opens_at,
    closesAt: response.voting_closes_at,
  };
}

/** The participant's votes in the edition, or null when they are not registered in it. */
export async function getPosterBallot(eventId: number): Promise<PosterBallot | null> {
  try {
    return toBallot(await httpGet<PosterBallotResponse>(`/poster-session/${eventId}/ballot/`, { auth: true }));
  } catch (error) {
    if (isNotRegistered(error)) return null;
    throw error;
  }
}

/** Replaces the participant's votes with one for each of `posterIds`; an empty list withdraws them all. */
export async function savePosterBallot(eventId: number, posterIds: number[]): Promise<PosterBallot> {
  return toBallot(
    await httpPut<PosterBallotResponse>(`/poster-session/${eventId}/ballot/`, { posters: posterIds }, { auth: true }),
  );
}
