import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import { I18nextProvider } from 'react-i18next';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { DEFAULT_LOCALE, SECTION_ID } from '@/shared/config';
import { i18n } from '@/shared/i18n';
import { ReviewsSection } from './reviews-section';

describe('ReviewsSection', () => {
  beforeEach(() => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() => Promise.resolve(new Response('{"items":[]}'))),
    );
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('shows the anchored heading at once and loads the list and form on demand', async () => {
    const { container } = render(
      <QueryClientProvider client={new QueryClient()}>
        <I18nextProvider i18n={i18n}>
          <ReviewsSection />
        </I18nextProvider>
      </QueryClientProvider>,
    );

    expect(container.querySelector(`#${SECTION_ID.REVIEWS}`)).not.toBeNull();
    expect(
      screen.getByRole('heading', {
        name: i18n.getFixedT(DEFAULT_LOCALE, 'home')('reviews.title'),
      }),
    ).toBeInTheDocument();
    expect(
      await screen.findByRole('form', {
        name: i18n.getFixedT(DEFAULT_LOCALE, 'review')('form.label'),
      }),
    ).toBeInTheDocument();
  });
});
