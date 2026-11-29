'use client';

import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { SubmitReview, usePostReview } from '@/features/submit-review';
import { SECTION_ID, TURNSTILE_SITE_KEY } from '@/shared/config';
import { Section, SectionHeading } from '@/shared/ui';
import { ReviewList } from './review-list';

export const ReviewsSection = (): ReactNode => {
  const { t } = useTranslation('home');
  const postReview = usePostReview();

  return (
    <Section id={SECTION_ID.REVIEWS}>
      <SectionHeading title={t('reviews.title')} intro={t('reviews.intro')} />
      <div className="grid items-start gap-10 md:grid-cols-[minmax(0,1fr)_26rem]">
        <ReviewList />
        <SubmitReview onSubmit={postReview} siteKey={TURNSTILE_SITE_KEY} />
      </div>
    </Section>
  );
};
