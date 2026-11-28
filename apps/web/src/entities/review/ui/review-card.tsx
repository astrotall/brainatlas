'use client';

import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { formatDate } from '@/shared/lib';
import { StarRating } from '@/shared/ui';
import type { Review } from '../model/review';

export interface ReviewCardProps {
  review: Review;
}

export const ReviewCard = ({ review }: ReviewCardProps): ReactNode => {
  const { t, i18n } = useTranslation(['review', 'common']);
  const date = formatDate(review.createdAt, i18n.language);

  return (
    <figure className="m-0 flex flex-col gap-3">
      <StarRating
        value={review.rating}
        label={t('common:rating.value', { count: review.rating })}
      />
      <blockquote className="m-0 text-heading font-semibold tracking-heading md:text-heading-md">
        {review.text}
      </blockquote>
      <figcaption className="text-small text-muted">
        {review.translated
          ? t('review:card.translated', { date })
          : t('review:card.original', { date })}
      </figcaption>
    </figure>
  );
};
