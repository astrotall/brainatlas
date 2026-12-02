import type { WorkbookCategoryId, WorkbookTopic, WorkbookTopicId } from '@/entities/workbook';
import { matchesQuery } from '@/shared/lib';
import { ALL_CATEGORIES } from '../config/topic-filter';
import type { AllCategories } from '../config/topic-filter';

export type CategoryFilter = WorkbookCategoryId | AllCategories;

export interface TopicFilter {
  query: string;
  category: CategoryFilter;
}

export const filterTopics = (
  topics: readonly WorkbookTopic[],
  { query, category }: TopicFilter,
  searchText: (topicId: WorkbookTopicId) => string,
): WorkbookTopic[] =>
  topics.filter(
    (topic) =>
      (category === ALL_CATEGORIES || topic.category === category) &&
      matchesQuery(searchText(topic.id), query),
  );
