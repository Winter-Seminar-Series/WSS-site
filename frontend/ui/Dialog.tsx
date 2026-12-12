'use client';

import { X } from 'lucide-react';
import { useRef } from 'react';
import type { ReactNode, Ref } from 'react';

interface Props {
  /** Open it with `ref.current.showModal()` from the event that asks for it. */
  ref: Ref<HTMLDialogElement>;
  /** `id` of the title, for `aria-labelledby`. */
  id: string;
  title: string;
  description?: ReactNode;
  children: ReactNode;
  /** False while something is in flight: Escape, the close button and the backdrop then do nothing. */
  dismissible?: boolean;
  onClose?: () => void;
}

/**
 * A modal on the native <dialog>: the browser traps focus, makes the page behind inert, restores focus on close and
 * handles Escape. A bottom sheet on phones, a centred card from `sm` up.
 */
export function Dialog({ ref, id, title, description, children, dismissible = true, onClose }: Props) {
  // Where the press began: a text selection dragged out of the content ends with a click on the dialog itself.
  const pressedOnBackdrop = useRef(false);
  return (
    <dialog
      ref={ref}
      aria-labelledby={`${id}-title`}
      aria-describedby={description ? `${id}-description` : undefined}
      onCancel={(event) => {
        if (!dismissible) event.preventDefault();
      }}
      onClose={onClose}
      // A press that starts and ends on the dialog element itself, outside its content, is a click on the backdrop.
      onPointerDown={(event) => {
        pressedOnBackdrop.current = event.target === event.currentTarget;
      }}
      onClick={(event) => {
        const onBackdrop = pressedOnBackdrop.current && event.target === event.currentTarget;
        pressedOnBackdrop.current = false;
        if (dismissible && onBackdrop) event.currentTarget.close();
      }}
      className="m-auto max-h-[min(92dvh,52rem)] w-[min(100%-2rem,34rem)] overflow-hidden rounded-3xl bg-surface p-0 text-ink shadow-lift ring-1 ring-line-soft backdrop:bg-ink/45 backdrop:backdrop-blur-[2px] open:flex open:flex-col motion-safe:open:animate-[rise_0.35s_var(--ease-snap)_both] max-sm:mb-0 max-sm:w-full max-sm:max-w-none max-sm:rounded-b-none"
    >
      <header className="flex items-start justify-between gap-4 border-b border-line-soft px-5 pt-5 pb-4 md:px-7 md:pt-6">
        <div className="min-w-0">
          <h2 id={`${id}-title`} className="text-xl font-extrabold tracking-tight md:text-2xl">
            {title}
          </h2>
          {description && (
            <p id={`${id}-description`} className="mt-1 text-[0.9375rem] text-muted">
              {description}
            </p>
          )}
        </div>
        <form method="dialog">
          <button
            type="submit"
            aria-label="Close"
            disabled={!dismissible}
            className="-me-2 -mt-1 flex size-11 shrink-0 items-center justify-center rounded-full text-muted transition-colors hover:bg-surface-hover hover:text-ink disabled:opacity-40"
          >
            <X className="size-5" aria-hidden />
          </button>
        </form>
      </header>
      <div className="min-h-0 overflow-y-auto overscroll-contain px-5 py-5 md:px-7 md:py-6">{children}</div>
    </dialog>
  );
}
