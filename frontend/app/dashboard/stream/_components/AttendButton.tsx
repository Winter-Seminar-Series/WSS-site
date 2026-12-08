'use client';

import { LoaderCircle, Play } from 'lucide-react';
import { useTransition } from 'react';

import { streamLinkAction } from '@/actions/dashboard.actions';
import { toast } from '@/lib/toast';
import { Button, type ButtonSize } from '@/ui/Button';

interface Props {
  eventId: number;
  live: boolean;
  size?: ButtonSize;
  className?: string;
}

export function AttendButton({ eventId, live, size, className = 'w-full sm:w-auto sm:min-w-28' }: Props) {
  const [pending, startTransition] = useTransition();

  const attend = () => {
    // Open synchronously so popup blockers allow it, then point it at the room once the link arrives.
    const tab = window.open('', '_blank');
    startTransition(async () => {
      const result = await streamLinkAction(eventId);
      if (!result.ok) {
        tab?.close();
        toast.error(result.error);
        return;
      }
      if (tab) tab.location.href = result.data;
      else window.location.href = result.data;
    });
  };

  return (
    <Button onClick={attend} disabled={pending} variant={live ? 'primary' : 'soft'} size={size} className={className}>
      {pending ? <LoaderCircle className="size-5 animate-spin" aria-hidden /> : <Play className="size-5" aria-hidden />}
      Join
    </Button>
  );
}
