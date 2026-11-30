import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { I18nextProvider } from 'react-i18next';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { DEFAULT_LOCALE, LOCALE } from '@/shared/config';
import { i18n } from '@/shared/i18n';
import { REVIEWS_SHOWN } from '../config/home-content';
import { ReviewList } from './review-list';

const t = i18n.getFixedT(DEFAULT_LOCALE, 'home');

const review = (index: number): object => ({
  id: `review-${index}`,
  rating: 5,
  text: `Отзыв номер ${index}`,
  lang: 'ru',
  translated: false,
  createdAt: '2026-11-28T09:15:00Z',
});

const listResponse = (count: number): Response =>
  new Response(
    JSON.stringify({ items: Array.from({ length: count }, (_, index) => review(index)) }),
  );

const renderList = (): void => {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <I18nextProvider i18n={i18n}>
        <ReviewList />
      </I18nextProvider>
    </QueryClientProvider>,
  );
};

describe('ReviewList', () => {
  afterEach(async () => {
    vi.unstubAllGlobals();
    await i18n.changeLanguage(DEFAULT_LOCALE);
  });

  it('announces loading, then shows the newest reviews up to the limit', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() => Promise.resolve(listResponse(50))),
    );
    renderList();

    expect(screen.getByRole('status')).toHaveTextContent(t('reviews.loading'));
    expect(await screen.findByText('Отзыв номер 0')).toBeInTheDocument();
    expect(screen.getAllByRole('listitem')).toHaveLength(REVIEWS_SHOWN);
    expect(screen.queryByText(`Отзыв номер ${REVIEWS_SHOWN}`)).toBeNull();
  });

  it('hides the rest behind a toggle that says how many there are', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() => Promise.resolve(listResponse(REVIEWS_SHOWN + 4))),
    );
    renderList();

    const toggle = await screen.findByRole('button', { name: t('reviews.showMore', { count: 4 }) });
    expect(toggle).toHaveAttribute('aria-expanded', 'false');

    await userEvent.click(toggle);
    expect(screen.getAllByRole('listitem')).toHaveLength(REVIEWS_SHOWN + 4);
    expect(toggle).toHaveAttribute('aria-expanded', 'true');
    expect(toggle).toHaveAccessibleName(t('reviews.showLess'));

    await userEvent.click(toggle);
    expect(screen.getAllByRole('listitem')).toHaveLength(REVIEWS_SHOWN);
  });

  it.each([0, 1, REVIEWS_SHOWN])('offers no toggle with %i reviews', async (count) => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() => Promise.resolve(listResponse(count))),
    );
    renderList();

    await screen.findByText(count === 0 ? t('reviews.empty') : 'Отзыв номер 0');
    expect(screen.queryByRole('button', { name: /отзыв/u })).toBeNull();
  });

  it('invites the first review when none is approved', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() => Promise.resolve(listResponse(0))),
    );
    renderList();

    expect(await screen.findByText(t('reviews.empty'))).toBeInTheDocument();
  });

  it('offers a retry after a failure and recovers', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        new Response('{"error":{"code":"service_unavailable"}}', { status: 503 }),
      )
      .mockResolvedValueOnce(listResponse(1));
    vi.stubGlobal('fetch', fetchMock);
    renderList();

    await userEvent.click(await screen.findByRole('button', { name: t('reviews.retry') }));

    expect(await screen.findByText('Отзыв номер 0')).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it('asks for the other language when the visitor switches', async () => {
    const fetchMock = vi.fn(() => Promise.resolve(listResponse(1)));
    vi.stubGlobal('fetch', fetchMock);
    renderList();
    await screen.findByText('Отзыв номер 0');

    await i18n.changeLanguage(LOCALE.EN);

    await vi.waitFor(() => {
      expect(fetchMock).toHaveBeenLastCalledWith('/api/reviews?lang=en', expect.anything());
    });
  });
});
