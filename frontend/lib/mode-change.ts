import type { ModeChangeKind, ModeChangeOutcome } from '@/types/mode-change.type';

/** `?modeChange=` on the registration page: how the last change went, said once after the redirect. */
export const MODE_CHANGE_PARAM = 'modeChange';

const OUTCOMES: readonly ModeChangeOutcome[] = ['upgraded', 'downgraded', 'pending', 'failed'];

export const outcomeOf = (kind: ModeChangeKind): ModeChangeOutcome => (kind === 'upgrade' ? 'upgraded' : 'downgraded');

/** The registration page announcing `outcome` at its top. */
export const outcomePath = (outcome: ModeChangeOutcome): string =>
  `/dashboard/register?${MODE_CHANGE_PARAM}=${outcome}`;

export function parseOutcome(value: string | string[] | undefined): ModeChangeOutcome | null {
  return OUTCOMES.find((outcome) => outcome === value) ?? null;
}
