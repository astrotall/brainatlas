import type { TFunction } from 'i18next';
import {
  REVIEW_NAME_MAX_LENGTH,
  REVIEW_TEXT_MAX_LENGTH,
  REVIEW_TEXT_MIN_LENGTH,
} from '../config/review-limits';
import { SUBMIT_FAILURE } from '../lib/submit-failure';
import type { SubmitFailure } from '../lib/submit-failure';
import { REVIEW_ERROR } from '../lib/validate-review';
import type { ReviewError } from '../lib/validate-review';

type ReviewT = TFunction<'review'>;

const validationMessage = (t: ReviewT, error: ReviewError): string => {
  if (error === REVIEW_ERROR.RATING_MISSING) {
    return t('errors.ratingMissing');
  }
  if (error === REVIEW_ERROR.NAME_MISSING) {
    return t('errors.nameMissing');
  }
  if (error === REVIEW_ERROR.NAME_TOO_LONG) {
    return t('errors.nameTooLong', { count: REVIEW_NAME_MAX_LENGTH });
  }
  if (error === REVIEW_ERROR.TEXT_TOO_SHORT) {
    return t('errors.textTooShort', { count: REVIEW_TEXT_MIN_LENGTH });
  }
  if (error === REVIEW_ERROR.TEXT_TOO_LONG) {
    return t('errors.textTooLong', { count: REVIEW_TEXT_MAX_LENGTH });
  }
  return t('errors.turnstilePending');
};

const failureMessage = (t: ReviewT, failure: SubmitFailure): string => {
  switch (failure.kind) {
    case SUBMIT_FAILURE.LINKS:
      return t('errors.linksNotAllowed');
    case SUBMIT_FAILURE.NAME_MISSING:
      return t('errors.nameMissing');
    case SUBMIT_FAILURE.NAME_LINKS:
      return t('errors.nameLinksNotAllowed');
    case SUBMIT_FAILURE.NAME_TOO_LONG:
      return t('errors.nameTooLong', { count: REVIEW_NAME_MAX_LENGTH });
    case SUBMIT_FAILURE.TOO_SHORT:
      return t('errors.textTooShortAfterCleanup', { count: REVIEW_TEXT_MIN_LENGTH });
    case SUBMIT_FAILURE.TOO_LONG:
      return t('errors.textTooLong', { count: REVIEW_TEXT_MAX_LENGTH });
    case SUBMIT_FAILURE.TURNSTILE:
      return t('errors.turnstileFailed');
    case SUBMIT_FAILURE.RATE_LIMITED:
      return failure.retryAfterMinutes === null
        ? t('errors.rateLimitedLater')
        : t('errors.rateLimited', { count: failure.retryAfterMinutes });
    case SUBMIT_FAILURE.UNAVAILABLE:
      return t('errors.failed');
  }
};

export const reviewErrorMessage = (
  t: ReviewT,
  error: ReviewError | null,
  failure: SubmitFailure | null,
): string | null => {
  if (error !== null) {
    return validationMessage(t, error);
  }
  return failure === null ? null : failureMessage(t, failure);
};

export const REVIEW_FIELD = {
  RATING: 'rating',
  NAME: 'name',
  TEXT: 'text',
} as const;

export type ReviewField = (typeof REVIEW_FIELD)[keyof typeof REVIEW_FIELD];

const NAME_ERRORS: readonly (ReviewError | SubmitFailure['kind'])[] = [
  REVIEW_ERROR.NAME_MISSING,
  REVIEW_ERROR.NAME_TOO_LONG,
  SUBMIT_FAILURE.NAME_MISSING,
  SUBMIT_FAILURE.NAME_LINKS,
  SUBMIT_FAILURE.NAME_TOO_LONG,
];

const TEXT_ERRORS: readonly (ReviewError | SubmitFailure['kind'])[] = [
  REVIEW_ERROR.TEXT_TOO_SHORT,
  REVIEW_ERROR.TEXT_TOO_LONG,
  SUBMIT_FAILURE.LINKS,
  SUBMIT_FAILURE.TOO_SHORT,
  SUBMIT_FAILURE.TOO_LONG,
];

export const reviewErrorField = (
  error: ReviewError | null,
  failure: SubmitFailure | null,
): ReviewField | null => {
  const reason = error ?? failure?.kind ?? null;
  if (reason === null) {
    return null;
  }
  if (reason === REVIEW_ERROR.RATING_MISSING) {
    return REVIEW_FIELD.RATING;
  }
  if (NAME_ERRORS.includes(reason)) {
    return REVIEW_FIELD.NAME;
  }
  return TEXT_ERRORS.includes(reason) ? REVIEW_FIELD.TEXT : null;
};
