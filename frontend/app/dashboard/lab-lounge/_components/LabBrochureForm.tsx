'use client';

import { uploadLabBrochureAction } from '@/actions/dashboard.actions';
import { PdfUploadForm } from '@/components/dashboard/PdfUploadForm';
import { LAB_BROCHURE_TEMPLATE_HREF } from '@/lib/lab-lounge';
import type { LabBrochure } from '@/types/participant.type';
import { TextField } from '@/ui/FormField';

interface Props {
  current: LabBrochure | null;
  open: boolean;
}

export function LabBrochureForm({ current, open }: Props) {
  return (
    <PdfUploadForm
      id="lab-brochure"
      title="Lab Lounge brochure"
      description="Representing a lab? Upload its brochure as a PDF of up to 10 MB: what the lab does, its projects and how to join."
      action={uploadLabBrochureAction}
      currentUrl={current?.url ?? null}
      open={open}
      about={{ href: '/lab-lounge', label: 'About the Lab Lounge' }}
      template={{ href: LAB_BROCHURE_TEMPLATE_HREF, label: 'LaTeX brochure template' }}
      labels={{
        choose: 'Choose the brochure PDF',
        chooseAgain: 'Choose a new PDF',
        upload: 'Upload brochure',
        replace: 'Replace brochure',
        submitted: `You have submitted a brochure for ${current?.labName ?? 'your lab'}.`,
      }}
      fields={(values) => (
        <TextField
          label="Lab name"
          name="labName"
          required
          maxLength={200}
          autoComplete="organization"
          disabled={!open}
          defaultValue={values?.labName ?? current?.labName ?? ''}
        />
      )}
    />
  );
}
