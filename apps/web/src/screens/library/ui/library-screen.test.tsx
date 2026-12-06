import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { I18nextProvider } from 'react-i18next';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { countSources, LIBRARY_GROUP, LIBRARY_GROUPS } from '@/entities/library';
import { DEFAULT_LOCALE } from '@/shared/config';
import { i18n } from '@/shared/i18n';
import { LibraryScreen } from './library-screen';

const t = i18n.getFixedT(DEFAULT_LOCALE, 'library');
const TOTAL = countSources(LIBRARY_GROUPS);

const renderScreen = (): void => {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <I18nextProvider i18n={i18n}>
        <LibraryScreen />
      </I18nextProvider>
    </QueryClientProvider>,
  );
};

describe('LibraryScreen', () => {
  beforeEach(() => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() => Promise.resolve(new Response('{"today":0,"total":0}'))),
    );
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('lists every source, titles the tab and marks the header item', () => {
    renderScreen();

    expect(screen.getByText(t('page.count', { shown: TOTAL, total: TOTAL }))).toBeInTheDocument();
    expect(document.title).toBe(t('page.meta.title'));
    expect(screen.getByRole('link', { current: 'page' })).toBeInTheDocument();
  });

  it('narrows to one group', async () => {
    renderScreen();

    await userEvent.selectOptions(
      screen.getByLabelText(t('page.filter.label')),
      LIBRARY_GROUP.VIDEOS,
    );

    expect(screen.getAllByRole('heading', { level: 2 })).toHaveLength(1);
    expect(screen.getByRole('heading', { name: t('groups.videos.title') })).toBeInTheDocument();
  });

  it('searches and says so when nothing matches', async () => {
    renderScreen();
    const search = screen.getByLabelText(t('page.search.label'));

    await userEvent.type(search, 'TED');
    expect(
      screen.getByRole('link', { name: new RegExp(t('sources.tedSleep.label'), 'u') }),
    ).toBeInTheDocument();

    await userEvent.clear(search);
    await userEvent.type(search, 'zzzz');
    expect(screen.getByText(t('page.empty'))).toBeInTheDocument();
    expect(screen.getByText(t('page.count', { shown: 0, total: TOTAL }))).toBeInTheDocument();
  });

  it('offers the word a typo was meant to be and searches it on a click', async () => {
    renderScreen();

    await userEvent.type(screen.getByLabelText(t('page.search.label')), 'pubmde');
    await userEvent.click(screen.getByRole('button', { name: 'pubmed' }));

    expect(screen.getByLabelText(t('page.search.label'))).toHaveValue('pubmed');
    expect(screen.queryByText(t('page.empty'))).toBeNull();
  });
});
