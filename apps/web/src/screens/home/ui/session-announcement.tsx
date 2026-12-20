'use client';

import '../config/home-translations';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { localePath, PSYCHOLOGIST_SESSION_DATE, ROUTE } from '@/shared/config';
import { useLocale } from '@/shared/i18n';
import { formatDayMonth } from '@/shared/lib';
import { ButtonLink } from '@/shared/ui';

const TITLE_ID = 'session-announcement-title';

export const SessionAnnouncement = (): ReactNode => {
  const { t } = useTranslation('home');
  const locale = useLocale();

  return (
    <section aria-labelledby={TITLE_ID} className="px-5 pb-6 md:px-12 md:pb-12">
      <div className="flex flex-col items-start gap-4 rounded-panel border-2 border-brand-green bg-card p-6 md:p-10">
        <span className="text-nav font-bold text-brand-green">{t('session.eyebrow')}</span>
        <h2 id={TITLE_ID} className="m-0 text-heading-lg font-extrabold tracking-heading">
          {t('session.title', { date: formatDayMonth(PSYCHOLOGIST_SESSION_DATE, locale) })}
        </h2>
        <p className="m-0 max-w-intro text-body text-muted">{t('session.text')}</p>
        <ButtonLink href={localePath(ROUTE.PSYCHOLOGIST, locale)}>{t('session.ask')}</ButtonLink>
      </div>
    </section>
  );
};
