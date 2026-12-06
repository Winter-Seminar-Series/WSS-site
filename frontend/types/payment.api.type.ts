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
