import {
  REVIEW_RATING_MAX,
  REVIEW_RATING_MIN,
  REVIEW_TEXT_MAX_LENGTH,
  REVIEW_TEXT_MIN_LENGTH,
} from '../config/review-limits';

export const REVIEW_ERROR = {
  RATING_MISSING: 'ratingMissing',
  TEXT_TOO_SHORT: 'textTooShort',
  TEXT_TOO_LONG: 'textTooLong',
  TURNSTILE_PENDING: 'turnstilePending',
} as const;

export type ReviewError = (typeof REVIEW_ERROR)[keyof typeof REVIEW_ERROR];

export interface ReviewInput {
  rating: number;
  text: string;
}

export const normalizeReviewText = (text: string): string => text.normalize('NFC').trim();

export const countCodePoints = (text: string): number => [...text].length;

const isValidRating = (rating: number): boolean =>
  Number.isInteger(rating) && rating >= REVIEW_RATING_MIN && rating <= REVIEW_RATING_MAX;

export const validateReview = ({ rating, text }: ReviewInput): ReviewError | null => {
  if (!isValidRating(rating)) {
    return REVIEW_ERROR.RATING_MISSING;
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
