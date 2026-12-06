import { RowListSkeleton } from '@/components/skeletons/DashboardSkeletons';

export default function Loading() {
  return <RowListSkeleton label="Loading your referral code" rows={2} />;
}
