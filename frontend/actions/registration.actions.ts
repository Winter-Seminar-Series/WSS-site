'use server';

import { z } from 'zod';

import { createPayment, getPrice } from '@/api/payment.api';
import type { Order, Price } from '@/api/payment.api';
import { toLatinDigits } from '@/lib/digits';
import { errorMessage, firstIssue } from '@/lib/form';
import { isHttpError } from '@/services/http';
import type { ActionResult } from '@/types/participant.type';

const orderSchema = z
  .object({
    plans: z.array(z.number().int().positive()),
    addons: z.array(z.object({ addonId: z.number().int().positive(), quantity: z.number().int().positive() })),
    discountCode: z.string().trim().max(50, 'Discount codes must be 50 characters or fewer.').transform(toLatinDigits),
    referralCode: z
      .string()
      .trim()
      .max(20, 'Referral codes must be 20 characters or fewer.')
      .transform((code) => toLatinDigits(code).toUpperCase()),
  })
  .refine((order) => order.plans.length > 0 || order.addons.length > 0, { message: 'Choose a plan first.' });

// payment.services.resolve_referrer: an unknown code, or the participant's own.
const REFERRAL_ERRORS: Record<string, string> = {
  invalid_referral_code: 'This referral code is not valid.',
  self_referral: 'You cannot use your own referral code.',
};

export interface Quote {
  price: Price;
  discountApplied: boolean;
  discountInvalid: boolean;
  referralApplied: boolean;
  /** Why the referral code was rejected; '' when it was not. */
  referralError: string;
}

/** Called by TanStack Query whenever the selection or a code changes. */
export async function quoteAction(order: Order): Promise<ActionResult<Quote>> {
  const parsed = orderSchema.safeParse(order);
  if (!parsed.success) return { ok: false, error: firstIssue(parsed.error) };

  // A bad code is a 400 naming it: price the order without that code and say so. The API reports one error at a
  // time, so a basket with both codes wrong takes three requests.
  let attempt = parsed.data;
  let discountInvalid = false;
  let referralError = '';
  for (;;) {
    try {
      const { price, referralApplied } = await getPrice(attempt);
      const discountApplied = Boolean(attempt.discountCode);
      return { ok: true, data: { price, discountApplied, discountInvalid, referralApplied, referralError } };
    } catch (error) {
      if (!isHttpError(error, 400)) return { ok: false, error: errorMessage(error) };
      const code = error.code ?? '';
      if (attempt.referralCode && Object.hasOwn(REFERRAL_ERRORS, code)) {
        referralError = REFERRAL_ERRORS[code];
        attempt = { ...attempt, referralCode: '' };
      } else if (attempt.discountCode && code === 'invalid') {
        discountInvalid = true;
        attempt = { ...attempt, discountCode: '' };
      } else {
        return { ok: false, error: errorMessage(error) };
      }
    }
  }
}

export async function checkoutAction(order: Order): Promise<ActionResult<{ redirectUrl: string }>> {
  const parsed = orderSchema.safeParse(order);
  if (!parsed.success) return { ok: false, error: firstIssue(parsed.error) };

  try {
    const redirectUrl = await createPayment(parsed.data);
    return { ok: true, data: { redirectUrl } };
  } catch (error) {
    return { ok: false, error: errorMessage(error) };
  }
}
