'use server';

import { revalidatePath } from 'next/cache';
import { z } from 'zod';

import { requestModeChange } from '@/api/mode-change.api';
import { normalizeCardNumber, normalizeIban } from '@/lib/bank';
import { formError, formValues, validationState } from '@/lib/form';
import type { FormState } from '@/lib/form';
import { outcomeOf, outcomePath } from '@/lib/mode-change';

export interface ModeChangeState extends FormState {
  /** Where to go next: the bank, or back to the registration page once the change has been applied. */
  redirectUrl?: string;
}

const planSchema = z.coerce.number().int().positive();

// Field names follow the API's (`refund_card_number` → `refundCardNumber`), so formError puts its errors on them.
const refundSchema = z.object({
  refundCardNumber: z.string().transform((value, context) => {
    const card = normalizeCardNumber(value);
    if (!card) context.addIssue({ code: 'custom', message: 'Enter the 16 digits on the front of your card.' });
    return card ?? '';
  }),
  refundIban: z.string().transform((value, context) => {
    const iban = normalizeIban(value);
    if (!iban) context.addIssue({ code: 'custom', message: 'Enter the 24 digits after IR. Check them for a typo.' });
    return iban ?? '';
  }),
  refundAccountHolder: z
    .string()
    .trim()
    .min(3, 'Enter the name the account is registered under.')
    .max(100, 'Names must be 100 characters or fewer.'),
});

// A downgrade applies at once and cannot be undone; the form sends `confirm` when it asks for this.
const acknowledgementSchema = z.object({
  acknowledged: z.literal('on', { errorMap: () => ({ message: 'Please confirm you understand before switching.' }) }),
});

export async function changeModeAction(_prev: ModeChangeState, formData: FormData): Promise<ModeChangeState> {
  const plan = planSchema.safeParse(formData.get('plan'));
  if (!plan.success) return { error: 'Choose a mode of attendance.' };

  // Both checks run before either reports, so a single submit marks every field that needs fixing.
  const fields = Object.fromEntries(formData);
  const refundResult = formData.get('refund') === 'on' ? refundSchema.safeParse(fields) : null;
  const ackResult = formData.get('confirm') === 'on' ? acknowledgementSchema.safeParse(fields) : null;
  const issues = [refundResult, ackResult].flatMap((result) => (result && !result.success ? result.error.issues : []));
  if (issues.length) return validationState(new z.ZodError(issues), formData);
  const refund = refundResult?.success
    ? {
        cardNumber: refundResult.data.refundCardNumber,
        iban: refundResult.data.refundIban,
        accountHolder: refundResult.data.refundAccountHolder,
      }
    : null;

  try {
    const { change, redirectUrl } = await requestModeChange(plan.data, refund);
    if (redirectUrl) return { redirectUrl };
    revalidatePath('/dashboard', 'layout');
    return { redirectUrl: outcomePath(outcomeOf(change.kind)) };
  } catch (error) {
    return { ...formError(error), values: formValues(formData) };
  }
}
