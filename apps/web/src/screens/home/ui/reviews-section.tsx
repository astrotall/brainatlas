'use client';

import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { SECTION_ID } from '@/shared/config';
import { Section, SectionHeading } from '@/shared/ui';
import { ReviewList } from './review-list';

export const ReviewsSection = (): ReactNode => {
  const { t } = useTranslation('home');

  return (
    <Section id={SECTION_ID.REVIEWS}>
      <SectionHeading title={t('reviews.title')} intro={t('reviews.intro')} />
      <ReviewList />
    </Section>
  );
};
