import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import { I18nextProvider } from 'react-i18next';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { DEFAULT_LOCALE } from '@/shared/config';
import { i18n } from '@/shared/i18n';
import { PRIVACY_SECTIONS, THIRD_PARTY_POLICIES } from '../config/privacy-content';
import { PrivacyScreen } from './privacy-screen';

const t = i18n.getFixedT(DEFAULT_LOCALE, 'privacy');

describe('PrivacyScreen', () => {
  beforeEach(() => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() => Promise.resolve(new Response('{"today":0,"total":0}'))),
    );
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('shows every section, the update date and the third-party policies', () => {
    render(
      <QueryClientProvider client={new QueryClient()}>
        <I18nextProvider i18n={i18n}>
          <PrivacyScreen />
        </I18nextProvider>
      </QueryClientProvider>,
    );

    PRIVACY_SECTIONS.forEach((id) => {
      expect(screen.getByRole('heading', { name: t(`sections.${id}.title`) })).toBeInTheDocument();
    });
    expect(screen.getByText(/2026/u)).toBeInTheDocument();
    THIRD_PARTY_POLICIES.forEach((policy) => {
      expect(
        screen.getByRole('link', { name: new RegExp(t(`policies.${policy.id}`), 'u') }),
      ).toHaveAttribute('href', policy.href);
    });
    expect(document.title).toBe(t('meta.title'));
  });
});
