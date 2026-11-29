import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { I18nextProvider } from 'react-i18next';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { useWorkbookStore, WORKBOOK_TOPIC } from '@/entities/workbook';
import { DEFAULT_LOCALE, STORAGE_KEY } from '@/shared/config';
import { i18n } from '@/shared/i18n';
import { TopicNotes } from './topic-notes';

const t = i18n.getFixedT(DEFAULT_LOCALE, 'workbook');

const renderNotes = (): void => {
  render(
    <I18nextProvider i18n={i18n}>
      <TopicNotes topicId={WORKBOOK_TOPIC.MEMORY} />
    </I18nextProvider>,
  );
};

const field = (): HTMLElement => screen.getByLabelText(t('notes.label'));

const { createObjectURL, revokeObjectURL } = URL;

describe('TopicNotes', () => {
  beforeEach(() => {
    window.localStorage.setItem(STORAGE_KEY.WORKBOOK, '{"notes":{"memory":"старое"}}');
    useWorkbookStore.getState().hydrate();
  });

  afterEach(() => {
    vi.restoreAllMocks();
    URL.createObjectURL = createObjectURL;
    URL.revokeObjectURL = revokeObjectURL;
  });

  it('shows the saved note and saves every change', async () => {
    renderNotes();
    expect(field()).toHaveValue('старое');
    expect(screen.getByText(t('notes.autosave'))).toBeInTheDocument();

    await userEvent.type(field(), '!');

    expect(screen.getByText(t('notes.saved'))).toBeInTheDocument();
    expect(JSON.parse(window.localStorage.getItem(STORAGE_KEY.WORKBOOK) ?? '')).toMatchObject({
      notes: { memory: 'старое!' },
    });
  });

  it('clears the topic only after confirmation', async () => {
    const confirm = vi
      .spyOn(window, 'confirm')
      .mockReturnValueOnce(false)
      .mockReturnValueOnce(true);
    renderNotes();
    const clear = screen.getByRole('button', { name: t('notes.clear') });

    await userEvent.click(clear);
    expect(field()).toHaveValue('старое');

    await userEvent.click(clear);
    expect(confirm).toHaveBeenCalledWith(t('notes.confirmClear'));
    expect(field()).toHaveValue('');
    expect(screen.getByText(t('notes.cleared'))).toBeInTheDocument();
  });

  it('tells the visitor to export when the browser refuses to save', async () => {
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new DOMException('full', 'QuotaExceededError');
    });
    renderNotes();

    await userEvent.type(field(), '!');

    expect(field()).toHaveValue('старое!');
    expect(screen.getByText(t('notes.saveFailed'))).toBeInTheDocument();
  });

  it('exports every written note as a text file', async () => {
    const createUrl = vi.fn((_blob: Blob) => 'blob:notes');
    URL.createObjectURL = createUrl;
    URL.revokeObjectURL = vi.fn();
    const click = vi
      .spyOn(HTMLAnchorElement.prototype, 'click')
      .mockImplementation(() => undefined);
    renderNotes();

    await userEvent.click(screen.getByRole('button', { name: t('notes.export') }));

    const [blob] = createUrl.mock.calls[0] ?? [];
    const title = t('topics.memory.title');
    expect(click).toHaveBeenCalledOnce();
    expect(await blob?.text()).toBe(`${title}\n${'='.repeat(title.length)}\nстарое`);
  });
});
