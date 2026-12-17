import { LogOut } from 'lucide-react';
import type { Metadata } from 'next';

import { logoutAction } from '@/actions/auth.actions';
import { getIdCard } from '@/api/id-card.api';
import { getProfile } from '@/api/profile.api';
import { IdCard } from '@/app/dashboard/profile/_components/IdCard';
import { ProfileForm } from '@/app/dashboard/profile/_components/ProfileForm';
import { withAuth } from '@/lib/auth-guard';
import { REGISTRATION } from '@/lib/dashboard';
import { CURRENT_EDITION } from '@/lib/editions';
import { Button } from '@/ui/Button';

export const metadata: Metadata = { title: 'Profile' };

export default async function ProfilePage() {
  // Fetched together, so the card arrives with the form instead of pushing it down after it.
  const [profile, idCard] = await withAuth(
    () => Promise.all([getProfile(), REGISTRATION.idCardVisible ? getIdCard() : null]),
    '/dashboard/profile',
  );

  return (
    <div className="flex flex-col gap-5 md:gap-6">
      {idCard && <IdCard card={idCard} editionLabel={CURRENT_EDITION.label} />}
      <ProfileForm profile={profile} />
      {/* Phones also log out from the tab bar's More sheet, larger screens from the sidebar; people look here first. */}
      <form action={logoutAction} className="md:hidden">
        <Button type="submit" variant="outline" size="lg" className="w-full text-danger">
          <LogOut className="size-5" aria-hidden />
          Log out
        </Button>
      </form>
    </div>
  );
}
