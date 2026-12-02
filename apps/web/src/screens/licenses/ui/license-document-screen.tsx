import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import type { ReactNode } from 'react';
import { SiteFooter } from '@/widgets/site-footer';
import { SiteHeader } from '@/widgets/site-header';
import { PUBLIC_DIRECTORY, MAIN_CONTENT_ID } from '@/shared/config';
import { LICENSE_DOCUMENT, licenseDocument } from '../config/license-documents';
import type { LicenseDocumentId } from '../config/license-documents';
import { parseLicenseText } from '../lib/parse-license-text';
import { LicenseDocumentContent } from './license-document-content';

const LicenseDocumentScreen = async ({ id }: { id: LicenseDocumentId }): Promise<ReactNode> => {
  const document = licenseDocument(id);
  const text = await readFile(join(process.cwd(), PUBLIC_DIRECTORY, document.file), 'utf8');

  return (
    <div className="flex min-h-screen flex-col">
      <SiteHeader />
      <main id={MAIN_CONTENT_ID} className="flex-1">
        <LicenseDocumentContent document={document} blocks={parseLicenseText(text)} />
      </main>
      <SiteFooter />
    </div>
  );
};

export const FreesurferLicenseScreen = (): Promise<ReactNode> =>
  LicenseDocumentScreen({ id: LICENSE_DOCUMENT.FREESURFER });

export const AtlasDataLicenseScreen = (): Promise<ReactNode> =>
  LicenseDocumentScreen({ id: LICENSE_DOCUMENT.ATLAS_DATA });
