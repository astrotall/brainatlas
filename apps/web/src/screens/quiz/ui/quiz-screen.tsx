'use client';

import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { Quiz } from '@/features/take-quiz';
import { SiteFooter } from '@/widgets/site-footer';
import { NAV_KEY, SiteHeader } from '@/widgets/site-header';
import { MAIN_CONTENT_ID } from '@/shared/config';
import { PageHeading, Section } from '@/shared/ui';

export const QuizScreen = (): ReactNode => {
  const { t } = useTranslation('quiz');

  return (
    <div className="flex min-h-screen flex-col">
      <title>{t('meta.title')}</title>
      <SiteHeader activeItem={NAV_KEY.QUIZ} />
      <main id={MAIN_CONTENT_ID} className="flex-1">
        <Section>
          <PageHeading eyebrow={t('eyebrow')} title={t('title')} lead={t('lead')} />
          <div className="max-w-3xl">
            <Quiz />
          </div>
          <p className="m-0 max-w-intro text-small text-muted">{t('disclaimer')}</p>
        </Section>
      </main>
      <SiteFooter />
    </div>
  );
};
