import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { STORAGE_KEY } from '@/shared/config';
import { DEFAULT_WORKBOOK_TOPIC, WORKBOOK_TOPIC } from '../config/workbook-topics';
import { EMPTY_PROGRESS } from './workbook-progress';
import { useWorkbookStore } from './workbook-store';

const values = new Map<string, string>();

const memoryStorage = {
  getItem: (key: string): string | null => values.get(key) ?? null,
  setItem: (key: string, value: string): void => {
    values.set(key, value);
  },
  removeItem: (key: string): void => {
    values.delete(key);
  },
};

const stored = (): unknown => JSON.parse(values.get(STORAGE_KEY.WORKBOOK) ?? '');

describe('useWorkbookStore', () => {
  beforeEach(() => {
    values.clear();
    vi.stubGlobal('window', { localStorage: memoryStorage });
    useWorkbookStore.setState({
      progress: EMPTY_PROGRESS,
      hasHydrated: false,
      isSaveFailed: false,
    });
  });

  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it('hydrates from the legacy key', () => {
    memoryStorage.setItem(STORAGE_KEY.WORKBOOK, '{"currentTopic":"sleep"}');

    useWorkbookStore.getState().hydrate();

    expect(useWorkbookStore.getState().hasHydrated).toBe(true);
    expect(useWorkbookStore.getState().progress.currentTopic).toBe(WORKBOOK_TOPIC.SLEEP);
  });

  it('writes the legacy JSON shape', () => {
    useWorkbookStore.getState().hydrate();

    useWorkbookStore.getState().setNote(WORKBOOK_TOPIC.NEURON, 'аксон');

    expect(stored()).toEqual({
      notes: { neuron: 'аксон' },
      best: {},
      currentTopic: DEFAULT_WORKBOOK_TOPIC,
    });
  });

  it('never overwrites saved notes with an action that runs before hydration', () => {
    memoryStorage.setItem(STORAGE_KEY.WORKBOOK, '{"notes":{"memory":"keep"}}');

    useWorkbookStore.getState().selectTopic(WORKBOOK_TOPIC.SLEEP);

    expect(stored()).toEqual({
      notes: { memory: 'keep' },
      best: {},
      currentTopic: WORKBOOK_TOPIC.SLEEP,
    });
  });

  it('keeps the best score, not the latest one', () => {
    const { recordScore } = useWorkbookStore.getState();

    recordScore(WORKBOOK_TOPIC.SYNAPSE, 67);
    recordScore(WORKBOOK_TOPIC.SYNAPSE, 33);

    expect(useWorkbookStore.getState().progress.best).toEqual({ synapse: 67 });
  });

  it('keeps notes under unknown keys when it writes again', () => {
    memoryStorage.setItem(STORAGE_KEY.WORKBOOK, '{"notes":{"retired":"b"},"best":{"retired":40}}');
    useWorkbookStore.getState().hydrate();

    useWorkbookStore.getState().setNote(WORKBOOK_TOPIC.SLEEP, 'c');

    expect(stored()).toMatchObject({
      notes: { retired: 'b', sleep: 'c' },
      best: { retired: 40 },
    });
  });

  it('removes a cleared note instead of storing an empty one', () => {
    const { setNote, clearNote } = useWorkbookStore.getState();
    setNote(WORKBOOK_TOPIC.SENSES, 'палочки');
    setNote(WORKBOOK_TOPIC.MEMORY, 'память');

    clearNote(WORKBOOK_TOPIC.SENSES);

    expect(stored()).toMatchObject({ notes: { memory: 'память' } });
    expect(useWorkbookStore.getState().progress.notes).not.toHaveProperty('senses');
  });

  it('reports a failed write and keeps the change in memory', () => {
    vi.spyOn(memoryStorage, 'setItem').mockImplementation(() => {
      throw new Error('QuotaExceededError');
    });

    const isSaved = useWorkbookStore.getState().setNote(WORKBOOK_TOPIC.SLEEP, 'сон');

    expect(isSaved).toBe(false);
    expect(useWorkbookStore.getState().isSaveFailed).toBe(true);
    expect(useWorkbookStore.getState().progress.notes).toEqual({ sleep: 'сон' });
  });

  it('reports a failed write when there is no storage at all', () => {
    vi.stubGlobal('window', undefined);

    useWorkbookStore.getState().selectTopic(WORKBOOK_TOPIC.SLEEP);

    expect(useWorkbookStore.getState().isSaveFailed).toBe(true);
  });

  it('clears the failure once a write succeeds again', () => {
    useWorkbookStore.setState({ isSaveFailed: true });

    expect(useWorkbookStore.getState().recordScore(WORKBOOK_TOPIC.SLEEP, 100)).toBe(true);
    expect(useWorkbookStore.getState().isSaveFailed).toBe(false);
  });
});
