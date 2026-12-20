'use client';

import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { AskQuestion, usePostQuestion } from '@/features/ask-question';
import { SiteFooter } from '@/widgets/site-footer';
import { SiteHeader } from '@/widgets/site-header';
import { MAIN_CONTENT_ID, PSYCHOLOGIST_SESSION_DATE, TURNSTILE_SITE_KEY } from '@/shared/config';
import { useLocale } from '@/shared/i18n';
import { formatDayMonth } from '@/shared/lib';
import { PageHeading, Section } from '@/shared/ui';
import { QuestionCounter } from './question-counter';

export const PsychologistScreen = (): ReactNode => {
  const { t } = useTranslation('question');
  const locale = useLocale();
  const postQuestion = usePostQuestion();

  return (
    <div className="flex min-h-screen flex-col">
      <title>{t('meta.title')}</title>
      <SiteHeader />
      <main id={MAIN_CONTENT_ID} className="flex-1">
        <Section>
          <PageHeading
            eyebrow={t('eyebrow')}
            title={t('title')}
            lead={t('lead', { date: formatDayMonth(PSYCHOLOGIST_SESSION_DATE, locale) })}
          />
          <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-6 md:grid-cols-[minmax(0,1fr)_18rem]">
            <AskQuestion onSubmit={postQuestion} siteKey={TURNSTILE_SITE_KEY} />
            <QuestionCounter />
          </div>
        </Section>
      </main>
      <SiteFooter />
    </div>
  );
};
