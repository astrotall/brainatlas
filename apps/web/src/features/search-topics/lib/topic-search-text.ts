import { WORKBOOK_TOPICS } from '@/entities/workbook';
import type { WorkbookTopicId } from '@/entities/workbook';
import { LOCALES } from '@/shared/config';
import { i18n } from '@/shared/i18n';

const buildSearchText = (topicId: WorkbookTopicId): string => {
  const parts = LOCALES.flatMap((locale) => {
    const t = i18n.getFixedT(locale, 'workbook');
    return [
      t(`topics.${topicId}.title`),
      t(`topics.${topicId}.intro`),
      t(`topics.${topicId}.body`),
      t(`topics.${topicId}.keywords`),
    ];
  });
  return parts.join(' ').toLocaleLowerCase();
};

const SEARCH_TEXT = new Map<WorkbookTopicId, string>(
  WORKBOOK_TOPICS.map((topic) => [topic.id, buildSearchText(topic.id)]),
);

export const topicSearchText = (topicId: WorkbookTopicId): string => SEARCH_TEXT.get(topicId) ?? '';
