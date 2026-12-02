import { z } from 'zod';
import { DEFAULT_WORKBOOK_TOPIC, isWorkbookTopicId } from '../config/workbook-topics';
import type { WorkbookTopicId } from '../config/workbook-topics';

export interface WorkbookProgress {
  notes: Readonly<Record<string, string>>;
  best: Readonly<Record<string, number>>;
  currentTopic: WorkbookTopicId;
}

export const EMPTY_PROGRESS: WorkbookProgress = {
  notes: {},
  best: {},
  currentTopic: DEFAULT_WORKBOOK_TOPIC,
};

const MAX_PERCENT = 100;

const recordSchema = z.record(z.string(), z.unknown()).catch({});

const progressSchema = z
  .object({
    notes: recordSchema,
    best: recordSchema,
    currentTopic: z.unknown(),
  })
  .partial();

const keepStrings = (entries: Record<string, unknown>): Record<string, string> =>
  Object.fromEntries(
    Object.entries(entries).filter(
      (entry): entry is [string, string] => typeof entry[1] === 'string',
    ),
  );

const toPercent = (value: unknown): number => {
  const percent = Number(value);
  return Number.isFinite(percent) ? Math.min(Math.max(percent, 0), MAX_PERCENT) : 0;
};

const keepPercents = (entries: Record<string, unknown>): Record<string, number> =>
  Object.fromEntries(Object.entries(entries).map(([id, value]) => [id, toPercent(value)]));

const parseJson = (raw: string): unknown => {
  try {
    return JSON.parse(raw);
  } catch {
    return null;
  }
};

export const parseProgress = (raw: string | null): WorkbookProgress => {
  const result = progressSchema.safeParse(raw === null ? null : parseJson(raw));
  if (!result.success) {
    return EMPTY_PROGRESS;
  }
  const { notes = {}, best = {}, currentTopic } = result.data;
  return {
    notes: keepStrings(notes),
    best: keepPercents(best),
    currentTopic: isWorkbookTopicId(currentTopic) ? currentTopic : DEFAULT_WORKBOOK_TOPIC,
  };
};

export const serializeProgress = (progress: WorkbookProgress): string => JSON.stringify(progress);

export const bestScore = (progress: WorkbookProgress, topicId: WorkbookTopicId): number | null =>
  progress.best[topicId] ?? null;

export const topicNote = (progress: WorkbookProgress, topicId: WorkbookTopicId): string =>
  progress.notes[topicId] ?? '';
