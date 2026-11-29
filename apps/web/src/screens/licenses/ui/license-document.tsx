import type { ReactNode } from 'react';
import { toPublicPath } from '@/shared/config';
import type { PublicFile } from '@/shared/config';
import { Panel, TextLink, TEXT_LINK_UNDERLINE } from '@/shared/ui';

export interface LicenseDocumentProps {
  file: PublicFile;
  description: string;
  text: string;
  downloadLabel: string;
}

export const LicenseDocument = ({
  file,
  description,
  text,
  downloadLabel,
}: LicenseDocumentProps): ReactNode => (
  <section aria-labelledby={file} className="flex flex-col gap-4">
    <div className="flex flex-col gap-1.5">
      <h2 id={file} className="m-0 text-heading-md font-extrabold tracking-heading">
        {file}
      </h2>
      <p className="m-0 text-body text-muted">{description}</p>
    </div>
    <Panel className="max-h-96 overflow-auto">
      <pre className="m-0 font-mono text-fine whitespace-pre-wrap text-ink">{text}</pre>
    </Panel>
    <TextLink href={toPublicPath(file)} download underline={TEXT_LINK_UNDERLINE.ALWAYS}>
      {downloadLabel}
    </TextLink>
  </section>
);
