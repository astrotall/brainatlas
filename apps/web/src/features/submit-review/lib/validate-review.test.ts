import { describe, expect, it } from 'vitest';
import { REVIEW_TEXT_MAX_LENGTH, REVIEW_TEXT_MIN_LENGTH } from '../config/review-limits';
import {
  countCodePoints,
  normalizeReviewText,
  REVIEW_ERROR,
  validateReview,
} from './validate-review';

const textOf = (length: number): string => 'a'.repeat(length);

describe('validateReview', () => {
  it.each([0, 6, 2.5, -1, Number.NaN])('asks for a rating when it is %d', (rating) => {
    expect(validateReview({ rating, text: textOf(REVIEW_TEXT_MIN_LENGTH) })).toBe(
      REVIEW_ERROR.RATING_MISSING,
    );
  });

  it.each([
    [REVIEW_TEXT_MIN_LENGTH - 1, REVIEW_ERROR.TEXT_TOO_SHORT],
    [REVIEW_TEXT_MIN_LENGTH, null],
    [REVIEW_TEXT_MAX_LENGTH, null],
    [REVIEW_TEXT_MAX_LENGTH + 1, REVIEW_ERROR.TEXT_TOO_LONG],
  ])('judges a text of %i characters as %s', (length, expected) => {
    expect(validateReview({ rating: 5, text: textOf(length) })).toBe(expected);
  });

  it('does not count surrounding whitespace', () => {
    expect(
      validateReview({ rating: 5, text: `   ${textOf(REVIEW_TEXT_MIN_LENGTH - 1)}\n\t` }),
    ).toBe(REVIEW_ERROR.TEXT_TOO_SHORT);
  });

  it('counts an emoji outside the BMP as one character', () => {
    expect(countCodePoints('🧠'.repeat(REVIEW_TEXT_MIN_LENGTH))).toBe(REVIEW_TEXT_MIN_LENGTH);
    expect(validateReview({ rating: 5, text: '🧠'.repeat(REVIEW_TEXT_MIN_LENGTH) })).toBeNull();
  });

  it('normalises decomposed letters to NFC before counting', () => {
    const decomposed = 'ё'.repeat(REVIEW_TEXT_MIN_LENGTH);

    expect(countCodePoints(normalizeReviewText(decomposed))).toBe(REVIEW_TEXT_MIN_LENGTH);
  });
});
