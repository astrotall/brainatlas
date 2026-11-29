'use client';

import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import type { PublicFile } from '@/shared/config';
import { PageHeading, Section } from '@/shared/ui';
import type { LicenseDocumentId } from '../config/license-documents';
import { LicenseDocument } from './license-document';

export interface LoadedLicense {
  id: LicenseDocumentId;
  file: PublicFile;
  text: string;
}

export interface LicensesContentProps {
  licenses: readonly LoadedLicense[];
}

export const LicensesContent = ({ licenses }: LicensesContentProps): ReactNode => {
  const { t } = useTranslation('licenses');

  return (
    <Section>
      <title>{t('meta.title')}</title>
      <PageHeading title={t('title')} lead={t('intro')} />
      {licenses.map((license) => (
        <LicenseDocument
          key={license.id}
          file={license.file}
          description={t(`documents.${license.id}`)}
          text={license.text}
          downloadLabel={t('download')}
        />
      ))}
    </Section>
  );
};
