import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { I18nextProvider } from 'react-i18next';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { useWorkbookStore, WORKBOOK_TOPIC, WORKBOOK_TOPICS } from '@/entities/workbook';
import { DEFAULT_LOCALE, STORAGE_KEY } from '@/shared/config';
import { i18n } from '@/shared/i18n';
import { WorkbookScreen } from './workbook-screen';

const t = i18n.getFixedT(DEFAULT_LOCALE, 'workbook');

const renderScreen = (): void => {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <I18nextProvider i18n={i18n}>
        <WorkbookScreen />
      </I18nextProvider>
    </QueryClientProvider>,
  );
};

const topicList = (): HTMLElement => screen.getByRole('navigation', { name: t('list.title') });

const savedTopic = (): unknown =>
  JSON.parse(window.localStorage.getItem(STORAGE_KEY.WORKBOOK) ?? '{}').currentTopic;

describe('WorkbookScreen', () => {
  beforeEach(() => {
    useWorkbookStore.setState({ hasHydrated: false });
    vi.stubGlobal(
      'fetch',
      vi.fn(() => Promise.resolve(new Response('{"today":0,"total":0}'))),
    );
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('opens the topic the visitor had open last time', () => {
    window.localStorage.setItem(
      STORAGE_KEY.WORKBOOK,
      '{"currentTopic":"sleep","best":{"sleep":67}}',
    );

    renderScreen();

    expect(
      screen.getByRole('heading', { name: t('topics.sleep.title'), level: 2 }),
    ).toBeInTheDocument();
    expect(screen.getByText(t('lesson.best', { percent: 67 }))).toBeInTheDocument();
  });

  it('switches the lesson and remembers the choice', async () => {
    renderScreen();

    await userEvent.click(
      within(topicList()).getByRole('button', { name: new RegExp(t('topics.memory.title'), 'u') }),
    );

    expect(
      screen.getByRole('heading', { name: t('topics.memory.title'), level: 2 }),
    ).toBeInTheDocument();
    expect(savedTopic()).toBe(WORKBOOK_TOPIC.MEMORY);
  });

  it('moves to the first match when the search hides the open topic', async () => {
    renderScreen();

    await userEvent.type(screen.getByLabelText(t('search.label')), 'synapses');

    expect(
      screen.getByText(t('list.count', { shown: 1, total: WORKBOOK_TOPICS.length })),
    ).toBeInTheDocument();
    expect(
      screen.getByRole('heading', { name: t('topics.synapse.title'), level: 2 }),
    ).toBeInTheDocument();
    expect(savedTopic()).toBe(WORKBOOK_TOPIC.SYNAPSE);
  });

  it('keeps the open lesson and says so when nothing matches', async () => {
    renderScreen();

    await userEvent.click(screen.getByLabelText(t('search.label')));
    await userEvent.paste('zzzz');

    expect(screen.getByText(t('list.empty'))).toBeInTheDocument();
    expect(within(topicList()).queryAllByRole('button')).toHaveLength(0);
    expect(
      screen.getByRole('heading', { name: t('topics.neuron.title'), level: 2 }),
    ).toBeInTheDocument();
  });

  it('filters by category', async () => {
    renderScreen();

    await userEvent.selectOptions(screen.getByLabelText(t('filter.label')), 'biology');

    expect(within(topicList()).getAllByRole('button')).toHaveLength(2);
    expect(
      screen.getByRole('heading', { name: t('topics.hormones.title'), level: 2 }),
    ).toBeInTheDocument();
  });
});
