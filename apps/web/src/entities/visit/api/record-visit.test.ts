import { afterEach, describe, expect, it, vi } from 'vitest';
import { API_PATH } from '@/shared/config';

const loadRecordVisit = async (): Promise<() => void> => {
  vi.resetModules();
  const { recordVisit } = await import('./record-visit');
  return recordVisit;
};

describe('recordVisit', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('posts one bodiless, keepalive visit per page load however often it is called', async () => {
    const fetchMock = vi.fn(() => Promise.resolve(new Response(null, { status: 204 })));
    vi.stubGlobal('fetch', fetchMock);
    const recordVisit = await loadRecordVisit();

    recordVisit();
    recordVisit();

    expect(fetchMock).toHaveBeenCalledExactlyOnceWith(API_PATH.VISIT, {
      method: 'POST',
      keepalive: true,
    });
  });

  it('swallows a network failure and never retries', async () => {
    const fetchMock = vi.fn(() => Promise.reject(new TypeError('Failed to fetch')));
    vi.stubGlobal('fetch', fetchMock);
    const recordVisit = await loadRecordVisit();

    expect(() => {
      recordVisit();
    }).not.toThrow();
    await Promise.resolve();
    recordVisit();

    expect(fetchMock).toHaveBeenCalledOnce();
  });
});
