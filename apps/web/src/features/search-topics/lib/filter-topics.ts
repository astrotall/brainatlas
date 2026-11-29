import type { WorkbookCategoryId, WorkbookTopic, WorkbookTopicId } from '@/entities/workbook';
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
): WorkbookTopic[] => {
  const needle = query.trim().toLocaleLowerCase();
  return topics.filter(
    (topic) =>
      (category === ALL_CATEGORIES || topic.category === category) &&
      (needle === '' || searchText(topic.id).includes(needle)),
  );
};
