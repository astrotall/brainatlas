'use client';

import '../config/home-translations';
import { lazy, Suspense } from 'react';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { SECTION_ID } from '@/shared/config';
import { HydrateInDefaultLocale } from '@/shared/i18n';
import { Section, SectionHeading } from '@/shared/ui';

const ReviewsBody = lazy(() =>
  import('./reviews-body').then((module) => ({ default: module.ReviewsBody })),
);

const ReviewsFallback = (): ReactNode => (
  <div aria-hidden="true" className="min-h-120 rounded-panel border border-line bg-card" />
);

export const ReviewsSection = (): ReactNode => {
  const { t } = useTranslation('home');

  return (
    <Section id={SECTION_ID.REVIEWS}>
      <SectionHeading title={t('reviews.title')} intro={t('reviews.intro')} />
      <Suspense fallback={<ReviewsFallback />}>
        <HydrateInDefaultLocale>
          <ReviewsBody />
        </HydrateInDefaultLocale>
      </Suspense>
    </Section>
  );
};
