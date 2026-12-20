import { describe, expect, it } from 'vitest';
import { API_ERROR_CODE, ApiError } from '@/shared/api';
import { QUESTION_FAILURE, toQuestionFailure } from './question-failure';

const invalid = (field: string, reason: string): ApiError =>
  new ApiError(422, API_ERROR_CODE.VALIDATION_FAILED, [{ field, reason }]);

describe('toQuestionFailure', () => {
  it.each([
    ['a network error', new TypeError('Failed to fetch'), QUESTION_FAILURE.UNAVAILABLE],
    ['a 503', new ApiError(503, API_ERROR_CODE.SERVICE_UNAVAILABLE), QUESTION_FAILURE.UNAVAILABLE],
    [
      'a refused token',
      new ApiError(403, API_ERROR_CODE.TURNSTILE_FAILED),
      QUESTION_FAILURE.TURNSTILE,
    ],
    ['a link in the text', invalid('text', 'links_not_allowed'), QUESTION_FAILURE.LINKS],
    ['a text too short', invalid('text', 'too_short'), QUESTION_FAILURE.TOO_SHORT],
    ['a text too long', invalid('text', 'too_long'), QUESTION_FAILURE.TOO_LONG],
    ['a link in the name', invalid('name', 'links_not_allowed'), QUESTION_FAILURE.NAME_LINKS],
    ['a name too long', invalid('name', 'too_long'), QUESTION_FAILURE.NAME_TOO_LONG],
    ['an invalid name', invalid('name', 'invalid'), QUESTION_FAILURE.NAME_INVALID],
    ['an invalid contact', invalid('contact', 'invalid'), QUESTION_FAILURE.CONTACT_INVALID],
    [
      'a contact refused as a link',
      invalid('contact', 'links_not_allowed'),
      QUESTION_FAILURE.CONTACT_INVALID,
    ],
    ['a contact too long', invalid('contact', 'too_long'), QUESTION_FAILURE.CONTACT_TOO_LONG],
    ['an unknown reason', invalid('text', 'whatever'), QUESTION_FAILURE.UNAVAILABLE],
  ])('maps %s', (_case, error, kind) => {
    expect(toQuestionFailure(error).kind).toBe(kind);
  });

  it('reads the minutes to wait from the API cap', () => {
    expect(toQuestionFailure(new ApiError(429, API_ERROR_CODE.RATE_LIMITED, [], 61))).toEqual({
      kind: QUESTION_FAILURE.RATE_LIMITED,
      retryAfterMinutes: 2,
    });
  });

  it('treats the firewall plain-text 429 as a cap without minutes', () => {
    expect(toQuestionFailure(new ApiError(429, API_ERROR_CODE.UNKNOWN))).toEqual({
      kind: QUESTION_FAILURE.RATE_LIMITED,
      retryAfterMinutes: null,
    });
  });
});
