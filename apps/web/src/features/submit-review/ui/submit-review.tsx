'use client';

import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { toLocale } from '@/shared/config';
import { Panel } from '@/shared/ui';
import { SUBMIT_STATUS } from '../model/review-draft';
import type { SubmitReviewHandler } from '../model/review-draft';
import { useReviewForm } from '../model/use-review-form';
import { reviewErrorField, reviewErrorMessage } from './error-message';
import { ReviewForm } from './review-form';
import type { ReviewFormLabels } from './review-form';
import { ReviewSent } from './review-sent';
import { TurnstileWidget } from './turnstile-widget';

export interface SubmitReviewProps {
  onSubmit: SubmitReviewHandler;
  siteKey: string | null;
}

export const SubmitReview = ({ onSubmit, siteKey }: SubmitReviewProps): ReactNode => {
  const { t, i18n } = useTranslation('review');
  const { t: tCommon } = useTranslation('common');
  const locale = toLocale(i18n.language);
  const form = useReviewForm(onSubmit, locale);

  if (siteKey === null) {
    return (
      <Panel>
        <p className="m-0 text-body text-muted">{t('form.closed')}</p>
      </Panel>
    );
  }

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

  const labels: ReviewFormLabels = {
    form: t('form.label'),
    rating: t('form.rating'),
    name: t('form.name'),
    namePlaceholder: t('form.namePlaceholder'),
    text: t('form.text'),
    placeholder: t('form.placeholder'),
    submit: form.isPending ? t('form.submitting') : t('form.submit'),
    getStarLabel: (star) => tCommon('rating.value', { count: star }),
  };

  return (
    <ReviewForm
      labels={labels}
      rating={form.rating}
      name={form.name}
      text={form.text}
      errorMessage={reviewErrorMessage(t, form.error, form.failure)}
      errorField={reviewErrorField(form.error, form.failure)}
      isSubmitting={form.isPending}
      isSubmitBlocked={!form.hasToken}
      turnstile={
        <TurnstileWidget
          key={form.turnstileRound}
          siteKey={siteKey}
          language={locale}
          failedLabel={t('form.turnstileFailed')}
          onToken={form.changeToken}
        />
      }
      onRatingChange={form.changeRating}
      onNameChange={form.changeName}
      onTextChange={form.changeText}
      onSubmit={form.submit}
    />
  );
};
