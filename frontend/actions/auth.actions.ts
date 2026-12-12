'use server';

import { redirect } from 'next/navigation';
import { z } from 'zod';

import { changePassword, confirmPasswordReset, requestPasswordReset, signIn, signOut, signUp } from '@/api/auth.api';
import { formError, safeRedirectPath, validationState } from '@/lib/form';
import type { FormState } from '@/lib/form';
import { isHttpError } from '@/services/http';
import { clearSession, saveTokens } from '@/services/session';

const email = z
  .string()
  .trim()
  .toLowerCase()
  .email('Please enter a valid email address.')
  .max(254, 'Email must be 254 characters or fewer.');
// Mirrors the API's Django password validators; it also rejects common and all-numeric passwords.
const password = z.string().min(8, 'Password must be at least 8 characters long.');

// Not `password`: accounts created before the 8-character minimum must still be able to sign in.
const loginSchema = z.object({ email, password: z.string().min(1, 'Enter your password.') });

const newPasswordSchema = z
  .object({
    email,
    password,
    confirmPassword: z.string().min(1, 'Confirm your password.'),
  })
  .refine((data) => data.password === data.confirmPassword, {
    message: 'Passwords do not match.',
    path: ['confirmPassword'],
  });

export async function loginAction(_state: FormState, formData: FormData): Promise<FormState> {
  const parsed = loginSchema.safeParse(Object.fromEntries(formData));
  if (!parsed.success) return validationState(parsed.error, formData);

  try {
    await saveTokens(await signIn(parsed.data.email, parsed.data.password));
  } catch (error) {
    // A 401 here means wrong credentials, not an expired session (errorMessage's reading of 401).
    return isHttpError(error, 401)
      ? { ...formError(error, formData), error: 'Incorrect email or password.' }
      : formError(error, formData);
  }
  redirect(safeRedirectPath(formData.get('next'), '/dashboard/profile'));
}

export async function signUpAction(_state: FormState, formData: FormData): Promise<FormState> {
  const parsed = newPasswordSchema
    .and(z.object({ email: email.pipe(z.string().max(150, 'Email must be 150 characters or fewer.')) }))
    .safeParse(Object.fromEntries(formData));
  if (!parsed.success) return validationState(parsed.error, formData);

  try {
    await signUp(parsed.data.email, parsed.data.password);
    await saveTokens(await signIn(parsed.data.email, parsed.data.password));
  } catch (error) {
    return formError(error, formData);
  }
  redirect('/dashboard/profile');
}

export async function requestPasswordResetAction(_state: FormState, formData: FormData): Promise<FormState> {
  const parsed = z.object({ email }).safeParse(Object.fromEntries(formData));
  if (!parsed.success) return validationState(parsed.error, formData);

  try {
    await requestPasswordReset(parsed.data.email);
  } catch (error) {
    return formError(error, formData);
  }
  return { success: 'Check your inbox — we sent you a link to reset your password.' };
}

export async function confirmPasswordResetAction(_state: FormState, formData: FormData): Promise<FormState> {
  const parsed = newPasswordSchema
    .and(z.object({ token: z.string().min(1, 'This reset link is invalid. Please request a new one.') }))
    .safeParse(Object.fromEntries(formData));
  if (!parsed.success) return validationState(parsed.error, formData);

  try {
    await confirmPasswordReset(parsed.data.email, parsed.data.password, parsed.data.token);
  } catch (error) {
    return formError(error, formData);
  }
  redirect('/login?reset=1');
}

export async function changePasswordAction(_state: FormState, formData: FormData): Promise<FormState> {
  const parsed = z
    .object({
      currentPassword: z.string().min(1, 'Enter your current password.'),
      password,
      confirmPassword: z.string().min(1, 'Confirm your password.'),
    })
    .refine((data) => data.password === data.confirmPassword, {
      message: 'New passwords do not match.',
      path: ['confirmPassword'],
    })
    .safeParse(Object.fromEntries(formData));
  if (!parsed.success) return validationState(parsed.error);

  try {
    await changePassword(parsed.data.currentPassword, parsed.data.password);
  } catch (error) {
    return formError(error);
  }
  return { success: 'Password changed.' };
}

export async function logoutAction(): Promise<void> {
  const refreshToken = await clearSession();
  if (refreshToken) {
    // Revoke it too, or a copy of the cookie would stay valid for the rest of the refresh token's 30 days. Signing out
    // must still work when the API is down or the token is already invalid, so a failure here only goes to the log.
    await signOut(refreshToken).catch((error: unknown) =>
      console.warn('Could not revoke the session on sign-out', error),
    );
  }
  redirect('/');
}
