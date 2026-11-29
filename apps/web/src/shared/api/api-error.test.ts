import { describe, expect, it } from 'vitest';
import { API_ERROR_CODE, readApiError } from './api-error';

const response = (body: string, status: number, headers: Record<string, string> = {}): Response =>
  new Response(body, { status, headers });

describe('readApiError', () => {
  it('reads the code and the field reasons of the error envelope', async () => {
    const error = await readApiError(
      response(
        JSON.stringify({
          error: {
            code: 'validation_failed',
            message: 'The request is invalid',
            fields: [{ field: 'text', message: 'x', reason: 'links_not_allowed' }],
          },
        }),
        422,
      ),
    );

    expect(error.status).toBe(422);
    expect(error.code).toBe(API_ERROR_CODE.VALIDATION_FAILED);
    expect(error.fields).toEqual([{ field: 'text', reason: 'links_not_allowed' }]);
    expect(error.isClientError).toBe(true);
  });

  it.each([
    ['120', 120],
    [' 7 ', 7],
    ['0', 0],
    ['-5', null],
    ['1.5', null],
    ['Wed, 21 Oct 2026 07:28:00 GMT', null],
    ['9999999999', null],
  ])('reads Retry-After %j as %j', async (header, seconds) => {
    const error = await readApiError(
      response('{"error":{"code":"rate_limited"}}', 429, { 'Retry-After': header }),
    );

    expect(error.retryAfterSeconds).toBe(seconds);
  });

  it.each([
    ['an HTML error page', '<html>502</html>'],
    ['an empty body', ''],
    ['an envelope without a code', '{"error":{}}'],
    ['a bare array', '[]'],
  ])('falls back to an unknown error for %s', async (_case, body) => {
    const error = await readApiError(response(body, 502));

    expect(error.code).toBe(API_ERROR_CODE.UNKNOWN);
    expect(error.isClientError).toBe(false);
  });

  it('treats a code the client does not know as unknown', async () => {
    const error = await readApiError(response('{"error":{"code":"teapot"}}', 418));

    expect(error.code).toBe(API_ERROR_CODE.UNKNOWN);
  });

  it('keeps the code when the fields are malformed', async () => {
    const error = await readApiError(
      response('{"error":{"code":"validation_failed","fields":"oops"}}', 422),
    );

    expect(error.code).toBe(API_ERROR_CODE.VALIDATION_FAILED);
    expect(error.fields).toEqual([]);
  });
});
