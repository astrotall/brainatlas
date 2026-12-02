'use client';

import type { ReactNode } from 'react';
import { SubmitReview, usePostReview } from '@/features/submit-review';
import { TURNSTILE_SITE_KEY } from '@/shared/config';
import { ReviewList } from './review-list';

export const ReviewsBody = (): ReactNode => {
  const postReview = usePostReview();

  return (
    <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-10 md:grid-cols-[minmax(0,1fr)_26rem]">
      <ReviewList />
      <SubmitReview onSubmit={postReview} siteKey={TURNSTILE_SITE_KEY} />
    </div>
  );
};
