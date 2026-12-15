'use client';

import { uploadPosterAction } from '@/actions/dashboard.actions';
import { PdfUploadForm } from '@/components/dashboard/PdfUploadForm';

interface Props {
  currentUrl: string | null;
  open: boolean;
}

export function PosterForm({ currentUrl, open }: Props) {
  return (
    <PdfUploadForm
      id="poster"
      title="Poster session competition"
      description="Upload your poster as a PDF of up to 10 MB."
      action={uploadPosterAction}
      currentUrl={currentUrl}
      open={open}
      about={{ href: '/poster-session', label: 'About the poster session' }}
      labels={{
        choose: 'Choose your poster PDF',
        chooseAgain: 'Choose a new PDF',
        upload: 'Upload poster',
        replace: 'Replace poster',
        submitted: 'You have submitted a poster.',
      }}
    />
  );
}
