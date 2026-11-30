'use client';

import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { localePath, ROUTE } from '@/shared/config';
import { useLocale } from '@/shared/i18n';
import { PageHeading, Section, TextLink } from '@/shared/ui';
import type { LicenseDocumentSource } from '../config/license-documents';
import { LICENSE_BLOCK } from '../lib/parse-license-text';
import type { LicenseBlock } from '../lib/parse-license-text';

export interface LicenseDocumentContentProps {
  document: LicenseDocumentSource;
  blocks: readonly LicenseBlock[];
}

export const LicenseDocumentContent = ({
  document,
  blocks,
}: LicenseDocumentContentProps): ReactNode => {
  const { t } = useTranslation('licenses');
  const locale = useLocale();
  const key = `documents.${document.id}` as const;

  return (
    <Section>
      <title>{t(`${key}.meta.title`)}</title>
      <TextLink href={localePath(ROUTE.LICENSES, locale)} className="self-start text-nav">
        {t('back')}
      </TextLink>
      <PageHeading title={t(`${key}.title`)} lead={t(`${key}.description`)} />
      <article className="flex max-w-heading flex-col gap-4">
        {blocks.map((block, index) =>
          block.kind === LICENSE_BLOCK.HEADING ? (
            <h2
              key={index}
              className="m-0 mt-4 text-heading font-extrabold tracking-heading first:mt-0"
            >
              {block.text}
            </h2>
          ) : (
            <p key={index} className="m-0 text-body text-ink">
              {block.text}
            </p>
          ),
        )}
      </article>
    </Section>
  );
};
