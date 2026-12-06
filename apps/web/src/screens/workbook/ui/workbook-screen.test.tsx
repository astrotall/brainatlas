import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { act, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { I18nextProvider } from 'react-i18next';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { useWorkbookStore, WORKBOOK_TOPIC, WORKBOOK_TOPICS } from '@/entities/workbook';
import { DEFAULT_LOCALE, STORAGE_KEY, workbookTopicPath } from '@/shared/config';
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
    window.history.replaceState(null, '', '/');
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

  it('says a test was not taken instead of showing an empty score', () => {
    renderScreen();

    expect(screen.getByText(t('lesson.notTaken'))).toBeInTheDocument();
    expect(screen.queryByText(t('lesson.best', { percent: 0 }))).toBeNull();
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

  it('keeps the open lesson and its saved choice while the search hides it', async () => {
    renderScreen();

    await userEvent.type(screen.getByLabelText(t('search.label')), 'synapses');

    expect(
      screen.getByText(t('list.count', { shown: 1, total: WORKBOOK_TOPICS.length })),
    ).toBeInTheDocument();
    expect(
      screen.getByRole('heading', { name: t('topics.neuron.title'), level: 2 }),
    ).toBeInTheDocument();
    expect(window.location.hash).toBe('');
    expect(window.localStorage.getItem(STORAGE_KEY.WORKBOOK)).toBeNull();
  });

  it('moves the focus to the lesson just chosen and links it to the atlas', async () => {
    renderScreen();

    await userEvent.click(
      within(topicList()).getByRole('button', { name: new RegExp(t('topics.memory.title'), 'u') }),
    );

    expect(screen.getByRole('region', { name: t('topics.memory.title') })).toHaveFocus();
    expect(screen.getByRole('link', { name: t('lesson.atlas') })).toHaveAttribute(
      'href',
      '/atlas?mode=p:memory',
    );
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
  });
});

describe('WorkbookScreen search suggestion', () => {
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

  it('offers the word a typo was meant to be and searches it on a click', async () => {
    renderScreen();

    await userEvent.type(screen.getByLabelText(t('search.label')), 'гипокамп');
    await userEvent.click(screen.getByRole('button', { name: 'гиппокамп' }));

    expect(screen.getByLabelText(t('search.label'))).toHaveValue('гиппокамп');
    expect(
      within(topicList()).getByRole('button', { name: new RegExp(t('topics.memory.title'), 'u') }),
    ).toBeInTheDocument();
  });
});

describe('WorkbookScreen address', () => {
  const scrollIntoView = vi.fn();

  beforeEach(() => {
    useWorkbookStore.setState({ hasHydrated: false });
    Element.prototype.scrollIntoView = scrollIntoView;
    vi.stubGlobal(
      'fetch',
      vi.fn(() => Promise.resolve(new Response('{"today":0,"total":0}'))),
    );
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    scrollIntoView.mockClear();
    window.history.replaceState(null, '', '/');
  });

  it('opens the topic from the address over the saved one and keeps the notes', () => {
    window.localStorage.setItem(
      STORAGE_KEY.WORKBOOK,
      '{"currentTopic":"sleep","notes":{"sleep":"REM"}}',
    );
    window.history.replaceState(null, '', workbookTopicPath(WORKBOOK_TOPIC.MEMORY));

    renderScreen();

    expect(
      screen.getByRole('heading', { name: t('topics.memory.title'), level: 2 }),
    ).toBeInTheDocument();
    expect(window.localStorage.getItem(STORAGE_KEY.WORKBOOK)).toContain('REM');
    expect(scrollIntoView).toHaveBeenCalled();
  });

  it.each(['#unknown', '#', '#%E0%A4%A', '#__proto__'])(
    'ignores %s and opens the saved topic',
    (hash) => {
      window.localStorage.setItem(STORAGE_KEY.WORKBOOK, '{"currentTopic":"sleep"}');
      window.history.replaceState(null, '', hash);

      renderScreen();

      expect(
        screen.getByRole('heading', { name: t('topics.sleep.title'), level: 2 }),
      ).toBeInTheDocument();
      expect(scrollIntoView).not.toHaveBeenCalled();
    },
  );

  it('puts the chosen topic in the address', async () => {
    renderScreen();

    await userEvent.click(
      within(topicList()).getByRole('button', { name: new RegExp(t('topics.memory.title'), 'u') }),
    );

    expect(window.location.hash).toBe(`#${WORKBOOK_TOPIC.MEMORY}`);
  });

  it('follows an address changed while the page is open', () => {
    renderScreen();

    window.history.replaceState(null, '', `#${WORKBOOK_TOPIC.SYNAPSE}`);
    act(() => {
      window.dispatchEvent(new Event('hashchange'));
    });

    expect(
      screen.getByRole('heading', { name: t('topics.synapse.title'), level: 2 }),
    ).toBeInTheDocument();
  });
});
