import type { ModeChangeKind, ModeChangeStatus } from '@/types/payment.api.type';

export type { ModeChangeKind, ModeChangeStatus };

/** Units of an add-on that leave with the old plan, and what comes back for them (Toman). */
export interface AddonRefund {
  addonId: number;
  quantity: number;
  amount: number;
}

/** What moving the registration to another mode of attendance costs. Amounts in Toman. */
export interface ModeChangeQuote {
  kind: ModeChangeKind;
  fromPlanId: number;
  toPlanId: number;
  amountDue: number;
  refundAmount: number;
  addonRefunds: AddonRefund[];
  /** Money comes back, so the participant must say where to send it. */
  needsRefundDetails: boolean;
}

/**
 * One other mode of attendance, as the registration page offers it. Modes the participant may not move to at all
 * (switched off for their plan, the edition has started) are left out rather than listed as unavailable.
 */
export type ModeChangeOption =
  | { status: 'available'; toPlanId: number; quote: ModeChangeQuote }
  | { status: 'unavailable'; toPlanId: number; reason: string; contactSupport: boolean };

export interface ModeChange {
  id: number;
  kind: ModeChangeKind;
  status: ModeChangeStatus;
  fromPlanId: number;
  toPlanId: number;
  amountDue: number;
  refundAmount: number;
  addonRefunds: AddonRefund[];
  /** ISO timestamp the organisers paid the refund, or null while it is owed (or none is). */
  refundedAt: string | null;
  refundCardLast4: string;
  createdAt: string;
}

/** Where the bank, or an applied change, sends the participant back to (`?modeChange=` on the registration page). */
export type ModeChangeOutcome = 'upgraded' | 'downgraded' | 'pending' | 'failed';
