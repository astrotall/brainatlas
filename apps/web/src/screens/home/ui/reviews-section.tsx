'use client';

import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { SECTION_ID } from '@/shared/config';
import { Section, SectionHeading } from '@/shared/ui';

export const ReviewsSection = (): ReactNode => {
  const { t } = useTranslation('home');

  return (
    <Section id={SECTION_ID.REVIEWS}>
      <SectionHeading title={t('reviews.title')} intro={t('reviews.intro')} />
    </Section>
  );
};
