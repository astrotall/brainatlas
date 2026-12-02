import { create } from 'zustand';
import { STORAGE_KEY } from '@/shared/config';
import { readStoredString, writeStoredString } from '@/shared/lib';
import type { WorkbookTopicId } from '../config/workbook-topics';
import { bestScore, EMPTY_PROGRESS, parseProgress, serializeProgress } from './workbook-progress';
import type { WorkbookProgress } from './workbook-progress';

interface WorkbookState {
  progress: WorkbookProgress;
  hasHydrated: boolean;
  isSaveFailed: boolean;
  hydrate: () => void;
  selectTopic: (topicId: WorkbookTopicId) => void;
  setNote: (topicId: WorkbookTopicId, note: string) => boolean;
  clearNote: (topicId: WorkbookTopicId) => boolean;
  recordScore: (topicId: WorkbookTopicId, percent: number) => boolean;
}

const withoutKey = (
  entries: Readonly<Record<string, string>>,
  removed: string,
): Record<string, string> =>
  Object.fromEntries(Object.entries(entries).filter(([key]) => key !== removed));

export const useWorkbookStore = create<WorkbookState>()((set, get) => {
  const save = (progress: WorkbookProgress): boolean => {
    const isSaved = writeStoredString(STORAGE_KEY.WORKBOOK, serializeProgress(progress));
    set({ progress, isSaveFailed: !isSaved });
    return isSaved;
  };

  const current = (): WorkbookProgress => {
    if (!get().hasHydrated) {
      get().hydrate();
    }
    return get().progress;
  };

  return {
    progress: EMPTY_PROGRESS,
    hasHydrated: false,
    isSaveFailed: false,
    hydrate: () => {
      set({ progress: parseProgress(readStoredString(STORAGE_KEY.WORKBOOK)), hasHydrated: true });
    },
    selectTopic: (topicId) => {
      save({ ...current(), currentTopic: topicId });
    },
    setNote: (topicId, note) => {
      const progress = current();
      return save({ ...progress, notes: { ...progress.notes, [topicId]: note } });
    },
    clearNote: (topicId) => {
      const progress = current();
      return save({ ...progress, notes: withoutKey(progress.notes, topicId) });
    },
    recordScore: (topicId, percent) => {
      const progress = current();
      const best = Math.max(bestScore(progress, topicId) ?? 0, percent);
      return save({ ...progress, best: { ...progress.best, [topicId]: best } });
    },
  };
});
