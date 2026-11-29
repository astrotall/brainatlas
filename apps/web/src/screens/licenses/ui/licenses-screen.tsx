import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import type { ReactNode } from 'react';
import { SiteFooter } from '@/widgets/site-footer';
import { SiteHeader } from '@/widgets/site-header';
import { PUBLIC_DIRECTORY } from '@/shared/config';
import { LICENSE_DOCUMENTS } from '../config/license-documents';
import { LicensesContent } from './licenses-content';
import type { LoadedLicense } from './licenses-content';

const loadLicenses = (): Promise<LoadedLicense[]> =>
  Promise.all(
    LICENSE_DOCUMENTS.map(async ({ id, file }) => ({
      id,
      file,
      text: await readFile(join(process.cwd(), PUBLIC_DIRECTORY, file), 'utf8'),
    })),
  );

export const LicensesScreen = async (): Promise<ReactNode> => {
  const licenses = await loadLicenses();

  return (
    <div className="flex min-h-screen flex-col">
      <SiteHeader />
      <main className="flex-1">
        <LicensesContent licenses={licenses} />
      </main>
      <SiteFooter />
    </div>
  );
};
