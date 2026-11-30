import { afterEach, describe, expect, it, vi } from 'vitest';
import { LOCALE } from '@/shared/config';
import { fetchReviews, parseReviews, reviewsUrl } from './fetch-reviews';

const REVIEW = {
  id: '0b6f7c1e-4a3d-4f2e-9c8b-7a6d5e4f3a21',
  rating: 5,
  text: 'Отличный курс.',
  lang: 'ru',
  translated: false,
  createdAt: '2026-11-28T09:15:00Z',
};

describe('reviews list', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it.each([LOCALE.RU, LOCALE.EN])('asks for the canonical query of %s only', (locale) => {
    expect(reviewsUrl(locale)).toBe(`/api/reviews?lang=${locale}`);
  });

  it('keeps valid reviews and drops malformed ones instead of failing the list', () => {
    expect(
      parseReviews([
        REVIEW,
        { ...REVIEW, rating: 6 },
        { ...REVIEW, rating: 4.5 },
        { ...REVIEW, lang: 'de' },
        { ...REVIEW, createdAt: 'yesterday' },
        { ...REVIEW, text: 42 },
        null,
        'review',
        { ...REVIEW, id: 'b', extra: '<script>' },
      ]),
    ).toEqual([REVIEW, { ...REVIEW, id: 'b' }]);
  });

  it('keeps the author name and drops a review whose name is empty or not a string', () => {
    expect(
      parseReviews([
        { ...REVIEW, id: 'named', name: 'Анна' },
        { ...REVIEW, id: 'empty', name: '' },
        { ...REVIEW, id: 'number', name: 7 },
        { ...REVIEW, id: 'null', name: null },
      ]),
    ).toEqual([{ ...REVIEW, id: 'named', name: 'Анна' }]);
  });

  it('keeps the text as data, markup included', () => {
    const text = '<img src=x onerror=alert(1)> {{7*7}}';

    expect(parseReviews([{ ...REVIEW, text }])).toEqual([{ ...REVIEW, text }]);
  });

  it('fetches and parses one locale', async () => {
    const fetchMock = vi.fn(() =>
      Promise.resolve(new Response(JSON.stringify({ items: [REVIEW] }), { status: 200 })),
    );
    vi.stubGlobal('fetch', fetchMock);

    await expect(fetchReviews(LOCALE.RU)).resolves.toEqual([REVIEW]);
    expect(fetchMock).toHaveBeenCalledWith('/api/reviews?lang=ru', {
      method: 'GET',
      headers: { Accept: 'application/json' },
    });
  });

  it('rejects a body without items', async () => {
    vi.stubGlobal('fetch', () => Promise.resolve(new Response('{"data":[]}', { status: 200 })));

    await expect(fetchReviews(LOCALE.EN)).rejects.toThrow();
  });
});
