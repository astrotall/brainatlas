import {
  REVIEW_NAME_MAX_LENGTH,
  REVIEW_RATING_MAX,
  REVIEW_RATING_MIN,
  REVIEW_TEXT_MAX_LENGTH,
  REVIEW_TEXT_MIN_LENGTH,
} from '../config/review-limits';

export const REVIEW_ERROR = {
  RATING_MISSING: 'ratingMissing',
  NAME_MISSING: 'nameMissing',
  NAME_TOO_LONG: 'nameTooLong',
  TEXT_TOO_SHORT: 'textTooShort',
  TEXT_TOO_LONG: 'textTooLong',
  TURNSTILE_PENDING: 'turnstilePending',
} as const;

export type ReviewError = (typeof REVIEW_ERROR)[keyof typeof REVIEW_ERROR];

export interface ReviewInput {
  rating: number;
  name: string;
  text: string;
}

export const normalizeReviewText = (text: string): string => text.normalize('NFC').trim();

const WHITESPACE_RUN = /\s+/u;

export const normalizeAuthorName = (name: string): string =>
  normalizeReviewText(name).split(WHITESPACE_RUN).filter(Boolean).join(' ');

export const countCodePoints = (text: string): number => [...text].length;

const isValidRating = (rating: number): boolean =>
  Number.isInteger(rating) && rating >= REVIEW_RATING_MIN && rating <= REVIEW_RATING_MAX;

export const validateReview = ({ rating, name, text }: ReviewInput): ReviewError | null => {
  if (!isValidRating(rating)) {
    return REVIEW_ERROR.RATING_MISSING;
  }
  const nameLength = countCodePoints(normalizeAuthorName(name));
  if (nameLength === 0) {
    return REVIEW_ERROR.NAME_MISSING;
  }
  if (nameLength > REVIEW_NAME_MAX_LENGTH) {
    return REVIEW_ERROR.NAME_TOO_LONG;
  }
  const length = countCodePoints(normalizeReviewText(text));
  if (length < REVIEW_TEXT_MIN_LENGTH) {
    return REVIEW_ERROR.TEXT_TOO_SHORT;
  }
  if (length > REVIEW_TEXT_MAX_LENGTH) {
    return REVIEW_ERROR.TEXT_TOO_LONG;
  }
  return null;
};
