export interface AddonLineRequest {
  addon: number;
  quantity: number;
}

export interface PriceRequest {
  plans: number[];
  /** Omitted when empty, so older backends keep accepting the body. */
  addons?: AddonLineRequest[];
  discount_code?: string;
  /** Omitted when empty. Never changes the price. */
  referral_code?: string;
}

/** Rial. */
export interface PriceResponse {
  total_price: number;
  calculated_price: number;
  /** Whether the referral code would be recorded at checkout. Absent from backends without referrals. */
  referral_applied?: boolean;
}

export interface CreatePaymentResponse {
  redirect_url: string;
}

export interface VerifyPaymentResponse {
  id: number;
  order_id: string;
  paid: boolean;
}

// --- Mode changes (backend payment/serializers.py, "Mode changes") --------------------------------------------------

export type ModeChangeKind = 'upgrade' | 'downgrade';
/** `review`: paid, but the registration was deleted meanwhile; an organiser settles it by hand. */
export type ModeChangeStatus = 'pending' | 'completed' | 'failed' | 'review';

/** Rial. */
export interface AddonRefundResponse {
  addon: number;
  quantity: number;
  amount: number;
}

/** POST /payment/mode-change/:event/quote/ `{plan}`. Amounts in Rial. */
export interface ModeChangeQuoteResponse {
  kind: ModeChangeKind;
  from_plan: number;
  to_plan: number;
  amount_due: number;
  refund_amount: number;
  addon_refunds: AddonRefundResponse[];
  applies_immediately: boolean;
  requires_refund_details: boolean;
}

/** One change as GET /payment/mode-change/:event/ lists it. The bank details never come back, only the card's last 4. */
export interface ModeChangeResponse {
  id: number;
  kind: ModeChangeKind;
  status: ModeChangeStatus;
  from_plan: number;
  to_plan: number;
  amount_due: number;
  refund_amount: number;
  addon_refunds: AddonRefundResponse[];
  refunded: boolean;
  refunded_at: string | null;
  refund_card_last4: string;
  created_at: string;
  completed_at: string | null;
}

export interface ModeChangeRequest {
  plan: number;
  refund_card_number?: string;
  refund_iban?: string;
  refund_account_holder?: string;
}

/** `redirect_url` is the bank when money is due; null when the change has already been applied. */
export interface CreateModeChangeResponse {
  change: ModeChangeResponse;
  redirect_url: string | null;
}
