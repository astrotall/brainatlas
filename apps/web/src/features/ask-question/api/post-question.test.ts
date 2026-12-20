import { afterEach, describe, expect, it, vi } from 'vitest';
import { API_PATH } from '@/shared/config';
import { postQuestion } from './post-question';

const TEXT = 'Как справиться с тревогой?';

const sentBody = async (name: string | null, contact: string | null): Promise<unknown> => {
  const fetchMock = vi.fn((_url: string, _init: RequestInit) =>
    Promise.resolve(Response.json({ status: 'delivered' }, { status: 202 })),
  );
  vi.stubGlobal('fetch', fetchMock);
  await postQuestion({ text: TEXT, name, contact, turnstileToken: 'token' });
  const [url, init] = fetchMock.mock.calls[0] ?? [];
  expect(url).toBe(API_PATH.QUESTIONS);
  return JSON.parse(String(init?.body));
};

describe('postQuestion', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('leaves out the name and the contact when they are not given', async () => {
    expect(await sentBody(null, null)).toEqual({ text: TEXT, turnstileToken: 'token' });
  });

  it('sends the name and the contact when they are given', async () => {
    expect(await sentBody('Анна', '@anna_k')).toEqual({
      text: TEXT,
      name: 'Анна',
      contact: '@anna_k',
      turnstileToken: 'token',
    });
  });
});
