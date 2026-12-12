import { CURRENT_EDITION } from '@/lib/editions';
import { httpGet, httpPost, isHttpError } from '@/services/http';
import type { AddonRefund, ModeChange, ModeChangeOption, ModeChangeQuote } from '@/types/mode-change.type';
import type {
  AddonRefundResponse,
  CreateModeChangeResponse,
  ModeChangeQuoteResponse,
  ModeChangeRequest,
  ModeChangeResponse,
} from '@/types/payment.api.type';

const RIAL_PER_TOMAN = 10;
const BASE = `/payment/mode-change/${CURRENT_EDITION.eventId}/`;

export interface RefundDetails {
  cardNumber: string;
  iban: string;
  accountHolder: string;
}

const toAddonRefunds = (lines: AddonRefundResponse[]): AddonRefund[] =>
  lines.map((line) => ({ addonId: line.addon, quantity: line.quantity, amount: line.amount / RIAL_PER_TOMAN }));

function toQuote(quote: ModeChangeQuoteResponse): ModeChangeQuote {
  return {
    kind: quote.kind,
    fromPlanId: quote.from_plan,
    toPlanId: quote.to_plan,
    amountDue: quote.amount_due / RIAL_PER_TOMAN,
    refundAmount: quote.refund_amount / RIAL_PER_TOMAN,
    addonRefunds: toAddonRefunds(quote.addon_refunds),
    needsRefundDetails: quote.requires_refund_details,
  };
}

function toModeChange(change: ModeChangeResponse): ModeChange {
  return {
    id: change.id,
    kind: change.kind,
    status: change.status,
    fromPlanId: change.from_plan,
    toPlanId: change.to_plan,
    amountDue: change.amount_due / RIAL_PER_TOMAN,
    refundAmount: change.refund_amount / RIAL_PER_TOMAN,
    addonRefunds: toAddonRefunds(change.addon_refunds),
    refundedAt: change.refunded_at,
    refundCardLast4: change.refund_card_last4,
    createdAt: change.created_at,
  };
}

// Refusals worth explaining on the page; every other one (switched off for the plan, the edition has started, the
// same plan…) means the mode is simply not offered.
// The value says whether the organisers can still make the change by hand.
const EXPLAINED: Record<string, boolean> = {
  plan_full: false,
  plan_closed: false,
  upgrade_after_downgrade: false,
  addons_block_mode_change: true,
  mode_change_needs_support: true,
};

async function optionFor(toPlanId: number): Promise<ModeChangeOption | null> {
  try {
    const quote = await httpPost<ModeChangeQuoteResponse>(`${BASE}quote/`, { plan: toPlanId }, { auth: true });
    return { status: 'available', toPlanId, quote: toQuote(quote) };
  } catch (error) {
    if (isHttpError(error, 401)) throw error;
    if (!isHttpError(error) || !error.code || !Object.hasOwn(EXPLAINED, error.code)) return null;
    return { status: 'unavailable', toPlanId, reason: error.message, contactSupport: EXPLAINED[error.code] };
  }
}

/**
 * Prices a move to each of `toPlanIds` for the signed-in participant. Never throws except for a lost session: the
 * registration page must render even when the API (or an older one without mode changes) refuses.
 */
export async function getModeChangeOptions(toPlanIds: number[]): Promise<ModeChangeOption[]> {
  const options = await Promise.all(toPlanIds.map(optionFor));
  return options.filter((option) => option !== null);
}

/** The participant's changes in the current edition, newest first. */
export async function getModeChanges(): Promise<ModeChange[]> {
  try {
    return (await httpGet<ModeChangeResponse[]>(BASE, { auth: true })).map(toModeChange);
  } catch (error) {
    // A backend from before mode changes has no such route.
    if (isHttpError(error, 404)) return [];
    throw error;
  }
}

/** Returns the bank's URL when money is due, or null when the change has already been applied. */
export async function requestModeChange(
  toPlanId: number,
  refund: RefundDetails | null,
): Promise<{ change: ModeChange; redirectUrl: string | null }> {
  const body: ModeChangeRequest = { plan: toPlanId };
  if (refund) {
    body.refund_card_number = refund.cardNumber;
    body.refund_iban = refund.iban;
    body.refund_account_holder = refund.accountHolder;
  }
  const response = await httpPost<CreateModeChangeResponse>(BASE, body, { auth: true });
  return { change: toModeChange(response.change), redirectUrl: response.redirect_url };
}

/** Idempotent. Throws a 409 `payment_pending` while the bank has not answered. */
export async function verifyModeChange(changeId: number): Promise<ModeChange> {
  return toModeChange(await httpGet<ModeChangeResponse>(`/payment/verify/mode-change/${changeId}/`, { auth: true }));
}
