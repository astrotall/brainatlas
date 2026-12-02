'use client';

import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { SiteFooter } from '@/widgets/site-footer';
import { SiteHeader } from '@/widgets/site-header';
import { localePath, ROUTE, MAIN_CONTENT_ID } from '@/shared/config';
import { useLocale } from '@/shared/i18n';
import { BUTTON_VARIANT, ButtonLink } from '@/shared/ui';
import { NotFoundRings } from './not-found-rings';

export const NotFoundScreen = (): ReactNode => {
  const { t } = useTranslation('notFound');
  const locale = useLocale();

  return (
    <div className="flex min-h-screen flex-col">
      <title>{t('meta.title')}</title>
      <SiteHeader />
      <main
        id={MAIN_CONTENT_ID}
        className="flex flex-1 flex-col items-center gap-5 px-5 py-16 text-center md:py-24"
      >
        <NotFoundRings />
        <span className="text-giant-sm font-extrabold tracking-title text-accent md:text-giant">
          {t('code')}
        </span>
        <h1 className="m-0 text-title-sm font-extrabold tracking-title">{t('title')}</h1>
        <p className="m-0 max-w-intro text-lead-sm text-muted">{t('text')}</p>
        <div className="mt-2 flex flex-wrap justify-center gap-3">
          <ButtonLink href={localePath(ROUTE.ROOT, locale)}>{t('home')}</ButtonLink>
          <ButtonLink href={ROUTE.ATLAS} variant={BUTTON_VARIANT.OUTLINE}>
            {t('atlas')}
          </ButtonLink>
        </div>
      </main>
      <SiteFooter />
    </div>
  );
};
