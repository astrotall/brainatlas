'use client';

import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { localePath } from '@/shared/config';
import { useLocale } from '@/shared/i18n';
import { PageHeading, Panel, Section, TextLink } from '@/shared/ui';
import { LICENSE_DOCUMENTS } from '../config/license-documents';

export const LicensesContent = (): ReactNode => {
  const { t } = useTranslation('licenses');
  const locale = useLocale();

  return (
    <Section>
      <title>{t('meta.title')}</title>
      <PageHeading title={t('title')} lead={t('intro')} />
      <ul className="m-0 grid list-none gap-6 p-0 md:grid-cols-2">
        {LICENSE_DOCUMENTS.map((document) => (
          <li key={document.id}>
            <Panel className="flex h-full flex-col gap-3">
              <h2 className="m-0 text-heading-md font-extrabold tracking-heading">
                {t(`documents.${document.id}.title`)}
              </h2>
              <p className="m-0 text-body text-muted">
                {t(`documents.${document.id}.description`)}
              </p>
              <TextLink href={localePath(document.route, locale)} className="mt-auto text-nav">
                {t('open')}
              </TextLink>
            </Panel>
          </li>
        ))}
      </ul>
    </Section>
  );
};
