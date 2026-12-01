import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import { I18nextProvider } from 'react-i18next';
import { afterEach, describe, expect, it, vi } from 'vitest';
import {
  API_PATH,
  DEFAULT_LOCALE,
  LOCALE,
  ROUTE,
  SECTION_ID,
  toSectionAnchor,
} from '@/shared/config';
import { i18n } from '@/shared/i18n';
import { SiteFooter } from './site-footer';

const t = i18n.getFixedT(DEFAULT_LOCALE, 'footer');

const stubStats = (body: string, status = 200): ReturnType<typeof vi.fn> => {
  const fetchMock = vi.fn(() => Promise.resolve(new Response(body, { status })));
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
};

const renderFooter = (isHome: boolean): void => {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <I18nextProvider i18n={i18n}>
        <SiteFooter isHome={isHome} />
      </I18nextProvider>
    </QueryClientProvider>,
  );
};

const counts = (): string[] =>
  screen.getAllByRole('definition').map((element) => element.textContent ?? '');

describe('SiteFooter', () => {
  afterEach(async () => {
    vi.unstubAllGlobals();
    await i18n.changeLanguage(DEFAULT_LOCALE);
  });

  it.each([true, false])(
    'always links the licence pages and the privacy policy (isHome: %s)',
    (isHome) => {
      stubStats('{"today":0,"total":0}');
      renderFooter(isHome);

      expect(screen.getByRole('link', { name: t('links.freesurfer') })).toHaveAttribute(
        'href',
        ROUTE.LICENSE_FREESURFER,
      );
      expect(screen.getByRole('link', { name: t('links.atlasData') })).toHaveAttribute(
        'href',
        ROUTE.LICENSE_ATLAS_DATA,
      );
      expect(screen.getByRole('link', { name: t('links.privacy') })).toHaveAttribute(
        'href',
        ROUTE.PRIVACY,
      );
    },
  );

  it('sends the home page back to the top and other pages home', () => {
    stubStats('{"today":0,"total":0}');
    renderFooter(true);
    expect(screen.getByRole('link', { name: t('up.home') })).toHaveAttribute(
      'href',
      toSectionAnchor(SECTION_ID.TOP),
    );
  });

  it('links inner pages back to the home page', () => {
    stubStats('{"today":0,"total":0}');
    renderFooter(false);
    expect(screen.getByRole('link', { name: t('up.page') })).toHaveAttribute('href', ROUTE.ROOT);
  });
});

describe('SiteFooter credits', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('links the Telegram channel and names who made the site', () => {
    stubStats('{"today":0,"total":0}');
    renderFooter(false);

    const telegram = screen.getByRole('link', { name: new RegExp(t('telegram'), 'u') });
    expect(telegram).toHaveAttribute('href', 'https://t.me/weareconnectedd');
    expect(telegram).toHaveAttribute('target', '_blank');
    const studio = screen.getByRole('link', { name: /Cerkovez Tech/u });
    expect(studio).toHaveAttribute('href', 'https://t.me/cerkoveztech');
    expect(studio).toHaveAttribute('target', '_blank');
    expect(studio.closest('p')).toHaveTextContent(/^Сделано в Cerkovez Tech/u);
  });
});

describe('SiteFooter visit counter', () => {
  afterEach(async () => {
    vi.unstubAllGlobals();
    await i18n.changeLanguage(DEFAULT_LOCALE);
  });

  it('shows a dash until the numbers arrive, then today and the total', async () => {
    const fetchMock = stubStats('{"today":42,"total":12345}');
    renderFooter(true);

    expect(counts()).toEqual([t('visits.unknown'), t('visits.unknown')]);
    expect(await screen.findByText('42')).toBeInTheDocument();
    expect(counts()).toEqual(['42', new Intl.NumberFormat(LOCALE.RU).format(12345)]);
    expect(fetchMock).toHaveBeenCalledWith(API_PATH.STATS, expect.anything());
  });

  it('formats the numbers for the interface language', async () => {
    stubStats('{"today":1500,"total":1234567}');
    await i18n.changeLanguage(LOCALE.EN);
    renderFooter(false);

    expect(await screen.findByText('1,500')).toBeInTheDocument();
    expect(screen.getByText('1,234,567')).toBeInTheDocument();
  });

  it.each([
    ['a 503', '{"error":{"code":"service_unavailable"}}', 503],
    ['a negative count', '{"today":-1,"total":5}', 200],
    ['a fractional count', '{"today":1.5,"total":5}', 200],
    ['today above the total', '{"today":9,"total":5}', 200],
    ['a string count', '{"today":"5","total":"5"}', 200],
    ['an HTML page', '<html></html>', 200],
  ])('keeps the dashes after %s', async (_case, body, status) => {
    const fetchMock = stubStats(body, status);
    renderFooter(true);

    await vi.waitFor(() => {
      expect(fetchMock).toHaveBeenCalled();
    });
    await new Promise((resolve) => {
      setTimeout(resolve, 0);
    });
    expect(counts()).toEqual([t('visits.unknown'), t('visits.unknown')]);
  });
});
