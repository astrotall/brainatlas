import { describe, expect, it } from 'vitest';
import {
  REVIEW_NAME_MAX_LENGTH,
  REVIEW_TEXT_MAX_LENGTH,
  REVIEW_TEXT_MIN_LENGTH,
} from '../config/review-limits';
import { REVIEW_ERROR, validateReview } from './validate-review';
import {
  countCodePoints,
  normalizeName as normalizeAuthorName,
  normalizeText as normalizeReviewText,
} from '@/shared/lib';

const textOf = (length: number): string => 'a'.repeat(length);

const NAME = 'Анна';

describe('validateReview', () => {
  it.each([0, 6, 2.5, -1, Number.NaN])('asks for a rating when it is %d', (rating) => {
    expect(validateReview({ rating, name: NAME, text: textOf(REVIEW_TEXT_MIN_LENGTH) })).toBe(
      REVIEW_ERROR.RATING_MISSING,
    );
  });

  it.each([
    [REVIEW_TEXT_MIN_LENGTH - 1, REVIEW_ERROR.TEXT_TOO_SHORT],
    [REVIEW_TEXT_MIN_LENGTH, null],
    [REVIEW_TEXT_MAX_LENGTH, null],
    [REVIEW_TEXT_MAX_LENGTH + 1, REVIEW_ERROR.TEXT_TOO_LONG],
  ])('judges a text of %i characters as %s', (length, expected) => {
    expect(validateReview({ rating: 5, name: NAME, text: textOf(length) })).toBe(expected);
  });

  it('does not count surrounding whitespace', () => {
    expect(
      validateReview({
        rating: 5,
        name: NAME,
        text: `   ${textOf(REVIEW_TEXT_MIN_LENGTH - 1)}\n\t`,
      }),
    ).toBe(REVIEW_ERROR.TEXT_TOO_SHORT);
  });

  it('counts an emoji outside the BMP as one character', () => {
    expect(countCodePoints('🧠'.repeat(REVIEW_TEXT_MIN_LENGTH))).toBe(REVIEW_TEXT_MIN_LENGTH);
    expect(
      validateReview({ rating: 5, name: NAME, text: '🧠'.repeat(REVIEW_TEXT_MIN_LENGTH) }),
    ).toBeNull();
  });

  it('normalises decomposed letters to NFC before counting', () => {
    const decomposed = 'ё'.repeat(REVIEW_TEXT_MIN_LENGTH);

    expect(countCodePoints(normalizeReviewText(decomposed))).toBe(REVIEW_TEXT_MIN_LENGTH);
  });
});

describe('the author name', () => {
  it.each(['', '   ', '\n\t', '\u00a0'])('is required: %j is not a name', (name) => {
    expect(validateReview({ rating: 5, name, text: textOf(REVIEW_TEXT_MIN_LENGTH) })).toBe(
      REVIEW_ERROR.NAME_MISSING,
    );
  });

  it.each([
    [REVIEW_NAME_MAX_LENGTH, null],
    [REVIEW_NAME_MAX_LENGTH + 1, REVIEW_ERROR.NAME_TOO_LONG],
  ])('judges a name of %i characters as %s', (length, expected) => {
    expect(
      validateReview({ rating: 5, name: 'я'.repeat(length), text: textOf(REVIEW_TEXT_MIN_LENGTH) }),
    ).toBe(expected);
  });

  it('counts the name after collapsing whitespace, as the server does', () => {
    const spaced = `  ${'a '.repeat(REVIEW_NAME_MAX_LENGTH / 2)}  `.replaceAll(' ', '   ');

    expect(normalizeAuthorName(spaced).length).toBeLessThanOrEqual(REVIEW_NAME_MAX_LENGTH);
    expect(
      validateReview({ rating: 5, name: spaced, text: textOf(REVIEW_TEXT_MIN_LENGTH) }),
    ).toBeNull();
  });

  it('collapses every whitespace run, line breaks included, into one space', () => {
    expect(normalizeAuthorName('  Анна \n\t Мария  ')).toBe('Анна Мария');
  });
});
