'use client';

import type { TFunction } from 'i18next';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { toLocale } from '@/shared/config';
import { REVIEW_TEXT_MAX_LENGTH, REVIEW_TEXT_MIN_LENGTH } from '../config/review-limits';
import { REVIEW_ERROR } from '../lib/validate-review';
import type { ReviewError } from '../lib/validate-review';
import { SUBMIT_STATUS } from '../model/review-draft';
import type { SubmitReviewHandler, SubmitStatus } from '../model/review-draft';
import { useReviewForm } from '../model/use-review-form';
import { ReviewForm } from './review-form';
import type { ReviewFormLabels } from './review-form';
import { ReviewSent } from './review-sent';
import { TurnstilePlaceholder } from './turnstile-placeholder';

const errorMessage = (
  t: TFunction<'review'>,
  error: ReviewError | null,
  status: SubmitStatus,
): string | null => {
  if (error === REVIEW_ERROR.RATING_MISSING) {
    return t('errors.ratingMissing');
  }
  if (error === REVIEW_ERROR.TEXT_TOO_SHORT) {
    return t('errors.textTooShort', { count: REVIEW_TEXT_MIN_LENGTH });
  }
  if (error === REVIEW_ERROR.TEXT_TOO_LONG) {
    return t('errors.textTooLong', { count: REVIEW_TEXT_MAX_LENGTH });
  }
  return status === SUBMIT_STATUS.FAILED ? t('errors.failed') : null;
};

export interface SubmitReviewProps {
  onSubmit: SubmitReviewHandler;
  turnstile?: ReactNode;
}

export const SubmitReview = ({ onSubmit, turnstile }: SubmitReviewProps): ReactNode => {
  const { t, i18n } = useTranslation('review');
  const { t: tCommon } = useTranslation('common');
  const form = useReviewForm(onSubmit, toLocale(i18n.language));
  const isSubmitting = form.isPending;

  const labels: ReviewFormLabels = {
    form: t('form.label'),
    rating: t('form.rating'),
    text: t('form.text'),
    placeholder: t('form.placeholder'),
    submit: isSubmitting ? t('form.submitting') : t('form.submit'),
    getStarLabel: (star) => tCommon('rating.value', { count: star }),
  };

  if (form.status === SUBMIT_STATUS.SENT) {
    return (
      <ReviewSent
        title={t('sent.title')}
        text={t('sent.text')}
        againLabel={t('sent.again')}
        onAgain={form.reset}
      />
    );
  }

  return (
    <ReviewForm
      labels={labels}
      rating={form.rating}
      text={form.text}
      errorMessage={errorMessage(t, form.error, form.status)}
      isSubmitting={isSubmitting}
      turnstile={turnstile ?? <TurnstilePlaceholder label={t('form.turnstile')} />}
      onRatingChange={form.changeRating}
      onTextChange={form.changeText}
      onSubmit={form.submit}
    />
  );
};
