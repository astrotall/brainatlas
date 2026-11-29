import { describe, expect, it } from 'vitest';
import { API_ERROR_CODE, ApiError } from '@/shared/api';
import { retryDelay, shouldRetry } from './query-client';

describe('query retry policy', () => {
  it.each([400, 403, 404, 422, 429])('never retries a %i', (status) => {
    expect(shouldRetry(0, new ApiError(status, API_ERROR_CODE.UNKNOWN))).toBe(false);
  });

  it.each([
    ['a 503', new ApiError(503, API_ERROR_CODE.SERVICE_UNAVAILABLE)],
    ['a network error', new TypeError('Failed to fetch')],
  ])('retries %s twice, then stops', (_case, error) => {
    expect(shouldRetry(0, error)).toBe(true);
    expect(shouldRetry(1, error)).toBe(true);
    expect(shouldRetry(2, error)).toBe(false);
  });

  it('backs off exponentially up to a ceiling', () => {
    expect([0, 1, 2, 3, 10].map(retryDelay)).toEqual([1000, 2000, 4000, 8000, 8000]);
  });
});
