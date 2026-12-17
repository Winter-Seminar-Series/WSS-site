export type Gender = 'M' | 'F' | 'O';
export type Grade = 'S' | 'B' | 'M' | 'P';

export interface TokenPairResponse {
  access: string;
  refresh: string;
}

/** `/profile/` — the participant's `ParticipantInfo` plus their account email. */
export interface ProfileResponse {
  id: number;
  email: string;
  first_name: string;
  last_name: string;
  national_code: string;
  phone_number: string;
  city: string;
  birth_date: string | null;
  gender: Gender;
  university: string;
  major: string;
  job: string;
  is_open_to_work: boolean;
  fields_of_interest: string;
  /** Empty until the participant picks one. */
  grade: Grade | '';
  introduction_method: string;
  linkedin: string;
  github: string;
}

export type ProfileUpdateRequest = Partial<Omit<ProfileResponse, 'id' | 'email'>>;

/** `/participation/:event/` */
export interface ParticipationResponse {
  plan: number;
  license_key: string | null;
}

/** `/addon/:event/` — units of each add-on the participant holds, summed over their purchases. */
export interface AddonHoldingResponse {
  addon: number;
  quantity: number;
}

/** `/attachment/` (every edition) and `/attachment/:event/` */
export interface AttachmentResponse {
  id: number;
  plan: string;
  /** `core_event.id`. Missing from a backend that predates the all-editions list. */
  event?: number;
  description: string;
  date: string;
  UUID: string;
}

/** `/file/:id/` */
export interface FileResponse {
  attachment: string;
}

export interface PosterImageResponse {
  image: string | null;
  /** Absent from backends older than the field. */
  title?: string;
}

/** `/poster-session/:event_id/posters/`: one of the edition's accepted posters. */
export interface AcceptedPosterResponse {
  id: number;
  /** Empty until the author or the organisers give one; absent from backends older than the field. */
  title?: string;
  author_name: string;
  /** Signed URL of the PDF; it expires. */
  image: string;
}

/** `/poster-session/:event_id/ballot/`: the participant's votes for the edition's posters. */
export interface PosterBallotResponse {
  posters: number[];
  updated_at: string | null;
  /** Only participants registered in person can vote. */
  can_vote: boolean;
  max_votes: number;
  voting_opens_at: string | null;
  voting_closes_at: string | null;
}

/** `/lab-lounge/:event_id/brochure/`: the brochure the participant sent for their lab. */
export interface LabBrochureResponse {
  lab_name: string;
  /** Signed URL. */
  file: string;
  updated_at: string;
}

/** `/cv/:event_id/`: the participant's CV for one edition. */
export interface CvResponse {
  /** Signed URL; it expires, so it is fetched fresh for every download (app/dashboard/cv/file). */
  file: string;
  file_name: string;
  /** Bytes. */
  size: number;
  uploaded_at: string;
  updated_at: string;
}

/** `/id-card/:event/`: only for participants registered in person (404 `no_in_person_registration` otherwise). */
export interface IdCardResponse {
  /** `p` + the edition's year + the participation id: `p20264844`. */
  participant_id: string;
  first_name: string;
  last_name: string;
}

/** GET /referral/<event_id>/. Deliberately nothing about the people referred. */
export interface ReferralResponse {
  code: string;
  referred_count: number;
}
