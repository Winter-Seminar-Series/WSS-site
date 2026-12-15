'use client';

import { uploadPosterAction } from '@/actions/dashboard.actions';
import { PdfUploadForm } from '@/components/dashboard/PdfUploadForm';
import type { PosterSubmission } from '@/types/participant.type';
import { TextField } from '@/ui/FormField';

interface Props {
  current: PosterSubmission | null;
  open: boolean;
}

export function PosterForm({ current, open }: Props) {
  return (
    <PdfUploadForm
      id="poster"
      title="Poster session competition"
      description="Give your poster a title and upload it as a PDF of up to 10 MB."
      action={uploadPosterAction}
      currentUrl={current?.url ?? null}
      open={open}
      about={{ href: '/poster-session', label: 'About the poster session' }}
      labels={{
        choose: 'Choose your poster PDF',
        chooseAgain: 'Choose a new PDF',
        upload: 'Upload poster',
        replace: 'Replace poster',
        submitted: 'You have submitted a poster.',
      }}
      fields={(values) => (
        <TextField
          label="Poster title"
          name="title"
          required
          maxLength={300}
          disabled={!open}
          defaultValue={values?.title ?? current?.title ?? ''}
        />
      )}
    />
  );
}
