import { describe, expect, it } from 'vitest';
import { API_ERROR_CODE, ApiError } from '@/shared/api';
import { SUBMIT_FAILURE, toSubmitFailure } from './submit-failure';

const validation = (field: string, reason: string): ApiError =>
  new ApiError(422, API_ERROR_CODE.VALIDATION_FAILED, [{ field, reason }]);

describe('toSubmitFailure', () => {
  it.each([
    ['links_not_allowed', SUBMIT_FAILURE.LINKS],
    ['too_short', SUBMIT_FAILURE.TOO_SHORT],
    ['too_long', SUBMIT_FAILURE.TOO_LONG],
    ['invalid', SUBMIT_FAILURE.UNAVAILABLE],
    ['constructor', SUBMIT_FAILURE.UNAVAILABLE],
    ['__proto__', SUBMIT_FAILURE.UNAVAILABLE],
  ])('maps a text error with reason %s', (reason, kind) => {
    expect(toSubmitFailure(validation('text', reason)).kind).toBe(kind);
  });

  it.each([
    ['required', SUBMIT_FAILURE.NAME_MISSING],
    ['links_not_allowed', SUBMIT_FAILURE.NAME_LINKS],
    ['too_long', SUBMIT_FAILURE.NAME_TOO_LONG],
    ['invalid', SUBMIT_FAILURE.UNAVAILABLE],
    ['toString', SUBMIT_FAILURE.UNAVAILABLE],
  ])('maps a name error with reason %s', (reason, kind) => {
    expect(toSubmitFailure(validation('name', reason)).kind).toBe(kind);
  });

  it('reports a link in the text before one in the name', () => {
    const both = new ApiError(422, API_ERROR_CODE.VALIDATION_FAILED, [
      { field: 'text', reason: 'links_not_allowed' },
      { field: 'name', reason: 'links_not_allowed' },
    ]);

    expect(toSubmitFailure(both).kind).toBe(SUBMIT_FAILURE.LINKS);
  });

  it('ignores reasons reported on other fields', () => {
    expect(toSubmitFailure(validation('rating', 'too_short')).kind).toBe(
      SUBMIT_FAILURE.UNAVAILABLE,
    );
  });

  it('asks for a new Turnstile check when the token was refused', () => {
    expect(toSubmitFailure(new ApiError(403, API_ERROR_CODE.TURNSTILE_FAILED))).toEqual({
      kind: SUBMIT_FAILURE.TURNSTILE,
      retryAfterMinutes: null,
    });
  });

  it.each([
    [0, 1],
    [1, 1],
    [60, 1],
    [61, 2],
    [3600, 60],
  ])('rounds a Retry-After of %i seconds up to %i minutes', (seconds, minutes) => {
    expect(
      toSubmitFailure(new ApiError(429, API_ERROR_CODE.RATE_LIMITED, [], seconds))
        .retryAfterMinutes,
    ).toBe(minutes);
  });

  it('says "later" when the limit gives no Retry-After', () => {
    expect(toSubmitFailure(new ApiError(429, API_ERROR_CODE.RATE_LIMITED))).toEqual({
      kind: SUBMIT_FAILURE.RATE_LIMITED,
      retryAfterMinutes: null,
    });
  });

  it.each([
    ['a 503', new ApiError(503, API_ERROR_CODE.SERVICE_UNAVAILABLE)],
    ['an unknown code', new ApiError(500, API_ERROR_CODE.UNKNOWN)],
    ['a network error', new TypeError('Failed to fetch')],
    ['a thrown string', 'boom'],
  ])('falls back to the generic failure for %s', (_case, error) => {
    expect(toSubmitFailure(error).kind).toBe(SUBMIT_FAILURE.UNAVAILABLE);
  });
});
