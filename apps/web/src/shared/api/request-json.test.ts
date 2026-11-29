import { afterEach, describe, expect, it, vi } from 'vitest';
import { z } from 'zod';
import { API_ERROR_CODE, ApiError } from './api-error';
import { requestJson } from './request-json';

const schema = z.object({ status: z.literal('pending') });

const stubFetch = (response: Response): ReturnType<typeof vi.fn> => {
  const fetchMock = vi.fn(() => Promise.resolve(response));
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
};

describe('requestJson', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('posts JSON and returns the parsed body', async () => {
    const fetchMock = stubFetch(new Response('{"status":"pending"}', { status: 202 }));

    await expect(
      requestJson({ url: '/api/reviews', method: 'POST', body: { rating: 5 }, schema }),
    ).resolves.toEqual({ status: 'pending' });
    expect(fetchMock).toHaveBeenCalledWith('/api/reviews', {
      method: 'POST',
      headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
      body: '{"rating":5}',
    });
  });

  it('throws the API error of a failed response', async () => {
    stubFetch(new Response('{"error":{"code":"turnstile_failed"}}', { status: 403 }));

    await expect(requestJson({ url: '/api/reviews', schema })).rejects.toMatchObject({
      status: 403,
      code: API_ERROR_CODE.TURNSTILE_FAILED,
    });
  });

  it.each([
    ['a body of the wrong shape', '{"status":"approved"}'],
    ['a body that is not JSON', 'ok'],
  ])('rejects %s even with a 2xx status', async (_case, body) => {
    stubFetch(new Response(body, { status: 200 }));

    const error: unknown = await requestJson({ url: '/x', schema }).catch(
      (caught: unknown) => caught,
    );

    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ code: API_ERROR_CODE.UNKNOWN });
  });
});
