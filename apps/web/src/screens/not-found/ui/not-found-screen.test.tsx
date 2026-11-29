import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { act, render } from '@testing-library/react';
import { I18nextProvider } from 'react-i18next';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { DEFAULT_LOCALE, LOCALE } from '@/shared/config';
import { i18n } from '@/shared/i18n';
import { NotFoundScreen } from './not-found-screen';

describe('NotFoundScreen', () => {
  beforeEach(() => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() => Promise.resolve(new Response('{"today":0,"total":0}'))),
    );
  });

  afterEach(async () => {
    vi.unstubAllGlobals();
    await i18n.changeLanguage(DEFAULT_LOCALE);
  });

  it('titles the tab in the interface language and follows a switch', async () => {
    render(
      <QueryClientProvider client={new QueryClient()}>
        <I18nextProvider i18n={i18n}>
          <NotFoundScreen />
        </I18nextProvider>
      </QueryClientProvider>,
    );
    expect(document.title).toBe(i18n.getFixedT(LOCALE.RU, 'notFound')('meta.title'));

    await act(async () => {
      await i18n.changeLanguage(LOCALE.EN);
    });

    expect(document.title).toBe(i18n.getFixedT(LOCALE.EN, 'notFound')('meta.title'));
  });
});
