import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render } from '@testing-library/react';
import { I18nextProvider } from 'react-i18next';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { SECTION_ID } from '@/shared/config';
import { i18n } from '@/shared/i18n';
import { HomeScreen } from './home-screen';

describe('HomeScreen', () => {
  beforeEach(() => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() => Promise.resolve(new Response('{"items":[]}'))),
    );
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it.each(Object.values(SECTION_ID))('renders the #%s section the header links to', (id) => {
    const { container } = render(
      <QueryClientProvider client={new QueryClient()}>
        <I18nextProvider i18n={i18n}>
          <HomeScreen />
        </I18nextProvider>
      </QueryClientProvider>,
    );

    expect(container.querySelector(`#${id}`)).not.toBeNull();
  });
});
