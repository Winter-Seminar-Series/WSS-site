'use client';

import { ArrowRight, Download, FileUp } from 'lucide-react';
import { useActionState } from 'react';
import type { ReactNode } from 'react';

import type { FormState } from '@/lib/form';
import { Alert } from '@/ui/Alert';
import { LinkButton, buttonClasses } from '@/ui/Button';
import { Panel } from '@/ui/Panel';
import { SubmitButton } from '@/ui/SubmitButton';
import { ValidatedForm, useFieldErrors } from '@/ui/ValidatedForm';

interface Props {
  /** Prefixes the panel and input ids: two of these share the page. */
  id: string;
  title: string;
  /** Shown while submission is open; once closed the panel says the deadline has passed. */
  description: string;
  action: (state: FormState, formData: FormData) => Promise<FormState>;
  /** Signed URL of what was sent before, or null when nothing was. */
  currentUrl: string | null;
  open: boolean;
  labels: { choose: string; chooseAgain: string; upload: string; replace: string; submitted: string };
  /** The public page describing the programme, linked beside the upload button. */
  about: { href: string; label: string };
  /** A template to start from, downloaded from the bucket. */
  template?: { href: string; label: string };
  /** Fields above the file picker, given the echoed values of a failed submit. */
  fields?: (values: Record<string, string> | undefined) => ReactNode;
}

const INITIAL_STATE: FormState = {};

export function PdfUploadForm({
  id,
  title,
  description,
  action,
  currentUrl,
  open,
  labels,
  about,
  template,
  fields,
}: Props) {
  const [state, formAction] = useActionState(action, INITIAL_STATE);
  const inputId = `${id}-file`;

  return (
    <Panel id={id} title={title} description={open ? description : 'The submission deadline has passed.'}>
      <ValidatedForm state={state} action={formAction} className="flex flex-col gap-5">
        <input type="hidden" name="replace" value={String(Boolean(currentUrl))} />
        {fields?.(state.values)}
        <label
          htmlFor={inputId}
          className={`flex flex-col items-center gap-3 rounded-2xl border-2 border-dashed border-line px-6 py-10 text-center transition-colors ${
            open
              ? 'cursor-pointer hover:border-brand-muted hover:bg-brand-soft/40 has-focus-visible:border-brand'
              : 'cursor-not-allowed bg-canvas'
          }`}
        >
          <span className="flex size-14 items-center justify-center rounded-full bg-brand-soft text-brand">
            <FileUp className="size-6" aria-hidden />
          </span>
          <span className="font-bold text-ink">{currentUrl ? labels.chooseAgain : labels.choose}</span>
          <FileInput id={inputId} open={open} />
        </label>

        {currentUrl && (
          <p className="text-[0.9375rem] text-muted">
            {labels.submitted}{' '}
            <a
              href={currentUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="font-bold text-brand-strong underline underline-offset-4"
            >
              View it
            </a>
          </p>
        )}
        {state.error && <Alert tone="error">{state.error}</Alert>}
        {state.success && <Alert tone="success">{state.success}</Alert>}
        <div className="flex flex-col gap-3 sm:flex-row sm:flex-wrap">
          <SubmitButton size="md" className="w-full sm:w-auto" disabled={!open}>
            {currentUrl ? labels.replace : labels.upload}
          </SubmitButton>
          <LinkButton href={about.href} variant="outline" className="w-full sm:w-auto">
            {about.label}
            <ArrowRight aria-hidden className="size-4" />
          </LinkButton>
          {template && (
            <a href={template.href} className={`${buttonClasses('outline')} w-full sm:w-auto`}>
              <Download aria-hidden className="size-4" />
              {template.label}
            </a>
          )}
        </div>
      </ValidatedForm>
    </Panel>
  );
}

function FileInput({ id, open }: { id: string; open: boolean }) {
  const error = useFieldErrors('file');
  return (
    <>
      <input
        id={id}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? `${id}-error` : undefined}
        name="file"
        type="file"
        accept="application/pdf"
        disabled={!open}
        required
        className="w-full max-w-xs text-sm text-muted file:me-3 file:min-h-10 file:rounded-full file:border-0 file:bg-surface file:px-4 file:font-semibold file:text-ink file:ring-1 file:ring-line"
      />
      {error && (
        <p id={`${id}-error`} className="text-sm font-medium text-danger">
          {error.join(' ')}
        </p>
      )}
    </>
  );
}
