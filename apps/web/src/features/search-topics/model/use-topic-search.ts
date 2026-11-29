import { useState } from 'react';
import { WORKBOOK_CATEGORIES, WORKBOOK_TOPICS } from '@/entities/workbook';
import type { WorkbookTopic, WorkbookTopicId } from '@/entities/workbook';
import { ALL_CATEGORIES } from '../config/topic-filter';
import { filterTopics } from '../lib/filter-topics';
import type { CategoryFilter, TopicFilter } from '../lib/filter-topics';
import { topicSearchText } from '../lib/topic-search-text';

export interface TopicSearchOptions {
  activeTopicId: WorkbookTopicId;
  onActiveTopicHidden: (topicId: WorkbookTopicId) => void;
}

export interface TopicSearch {
  filter: TopicFilter;
  shown: readonly WorkbookTopic[];
  setQuery: (query: string) => void;
  setCategory: (category: string) => void;
}

const INITIAL_FILTER: TopicFilter = { query: '', category: ALL_CATEGORIES };

const toCategoryFilter = (value: string): CategoryFilter =>
  WORKBOOK_CATEGORIES.find((category) => category === value) ?? ALL_CATEGORIES;

export const useTopicSearch = ({
  activeTopicId,
  onActiveTopicHidden,
}: TopicSearchOptions): TopicSearch => {
  const [filter, setFilter] = useState<TopicFilter>(INITIAL_FILTER);
  const shown = filterTopics(WORKBOOK_TOPICS, filter, topicSearchText);

  const apply = (next: TopicFilter): void => {
    setFilter(next);
    const nextShown = filterTopics(WORKBOOK_TOPICS, next, topicSearchText);
    const [first] = nextShown;
    if (first !== undefined && !nextShown.some((topic) => topic.id === activeTopicId)) {
      onActiveTopicHidden(first.id);
    }
  };

  return {
    filter,
    shown,
    setQuery: (query) => {
      apply({ ...filter, query });
    },
    setCategory: (category) => {
      apply({ ...filter, category: toCategoryFilter(category) });
    },
  };
};
