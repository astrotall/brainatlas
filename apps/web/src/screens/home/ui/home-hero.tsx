'use client';

import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { ROUTE, SECTION_ID, toSectionAnchor } from '@/shared/config';
import { BUTTON_VARIANT, ButtonLink, PageHeading } from '@/shared/ui';

export const HomeHero = (): ReactNode => {
  const { t } = useTranslation('home');

  return (
    <section className="flex flex-col gap-8 px-5 pt-10 pb-6 md:px-12 md:pt-18 md:pb-12">
      <PageHeading eyebrow={t('hero.eyebrow')} title={t('hero.title')} lead={t('hero.lead')} />
      <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
        <ButtonLink href={toSectionAnchor(SECTION_ID.COURSE)}>{t('hero.start')}</ButtonLink>
        <ButtonLink href={ROUTE.ATLAS} variant={BUTTON_VARIANT.GHOST}>
          {t('hero.openAtlas')}
        </ButtonLink>
        <ButtonLink href={ROUTE.WORKBOOK} variant={BUTTON_VARIANT.GHOST}>
          {t('hero.openBook')}
        </ButtonLink>
      </div>
    </section>
  );
};
