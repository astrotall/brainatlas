'use client';

import '../config/privacy-translations';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { SiteFooter } from '@/widgets/site-footer';
import { SiteHeader } from '@/widgets/site-header';
import { formatDate } from '@/shared/lib';
import { MAIN_CONTENT_ID } from '@/shared/config';
import { PageHeading, Section, TextLink } from '@/shared/ui';
import {
  PRIVACY_SECTIONS,
  PRIVACY_UPDATED_AT,
  THIRD_PARTY_POLICIES,
} from '../config/privacy-content';

export const PrivacyScreen = (): ReactNode => {
  const { t, i18n } = useTranslation('privacy');

  return (
    <div className="flex min-h-screen flex-col">
      <title>{t('meta.title')}</title>
      <SiteHeader />
      <main id={MAIN_CONTENT_ID} className="flex-1">
        <Section>
          <PageHeading eyebrow={t('eyebrow')} title={t('title')} lead={t('lead')} />
          <p className="m-0 text-small text-muted">
            {t('updated', { date: formatDate(PRIVACY_UPDATED_AT, i18n.language) })}
          </p>
          <div className="flex max-w-heading flex-col gap-8">
            {PRIVACY_SECTIONS.map((id) => (
              <section key={id} aria-labelledby={`privacy-${id}`} className="flex flex-col gap-2">
                <h2
                  id={`privacy-${id}`}
                  className="m-0 text-heading font-extrabold tracking-heading"
                >
                  {t(`sections.${id}.title`)}
                </h2>
                <p className="m-0 text-body">{t(`sections.${id}.text`)}</p>
              </section>
            ))}
          </div>
          <ul className="m-0 flex list-none flex-col gap-2 p-0 text-small">
            {THIRD_PARTY_POLICIES.map((policy) => (
              <li key={policy.id}>
                <TextLink href={policy.href} isExternal>
                  {t(`policies.${policy.id}`)}
                </TextLink>
              </li>
            ))}
          </ul>
        </Section>
      </main>
      <SiteFooter />
    </div>
  );
};
