'use client';

import '../config/home-translations';
import { useId, useState } from 'react';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { ReviewCard, useReviews } from '@/entities/review';
import { toLocale } from '@/shared/config';
import { Button, BUTTON_VARIANT } from '@/shared/ui';
import { REVIEW_SKELETONS, REVIEWS_SHOWN } from '../config/home-content';
import { ReviewsToggle } from './reviews-toggle';

const SKELETON_KEYS = Array.from({ length: REVIEW_SKELETONS }, (_, index) => `skeleton-${index}`);

export const ReviewList = (): ReactNode => {
  const { t, i18n } = useTranslation('home');
  const [isExpanded, setIsExpanded] = useState(false);
  const listId = useId();
  const reviews = useReviews(toLocale(i18n.language));

  if (reviews.isPending) {
    return (
      <div className="flex flex-col gap-6">
        <p role="status" className="m-0 text-small text-muted">
          {t('reviews.loading')}
        </p>
        {SKELETON_KEYS.map((key) => (
          <div
            key={key}
            aria-hidden="true"
            className="h-28 rounded-panel border border-line bg-card"
          />
        ))}
      </div>
    );
  }

  if (reviews.isError) {
    return (
      <div role="alert" className="flex flex-col items-start gap-4">
        <p className="m-0 text-body text-muted">{t('reviews.failed')}</p>
        <Button
          variant={BUTTON_VARIANT.OUTLINE}
          onClick={() => {
            void reviews.refetch();
          }}
        >
          {t('reviews.retry')}
        </Button>
      </div>
    );
  }

  if (reviews.data.length === 0) {
    return <p className="m-0 text-body text-muted">{t('reviews.empty')}</p>;
  }

  const hiddenCount = reviews.data.length - REVIEWS_SHOWN;
  const shown = isExpanded ? reviews.data : reviews.data.slice(0, REVIEWS_SHOWN);

  return (
    <div className="flex flex-col gap-10">
      <ul id={listId} className="m-0 flex list-none flex-col gap-10 p-0">
        {shown.map((review) => (
          <li key={review.id} className="border-t border-line pt-6">
            <ReviewCard review={review} />
          </li>
        ))}
      </ul>
      {hiddenCount > 0 ? (
        <ReviewsToggle
          label={isExpanded ? t('reviews.showLess') : t('reviews.showMore', { count: hiddenCount })}
          isExpanded={isExpanded}
          controls={listId}
          onToggle={() => {
            setIsExpanded((value) => !value);
          }}
        />
      ) : null}
    </div>
  );
};
