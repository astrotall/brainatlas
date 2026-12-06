import { useState } from 'react';
import { WORKBOOK_CATEGORIES, WORKBOOK_TOPICS } from '@/entities/workbook';
import { suggestQuery } from '@/shared/lib';
import type { WorkbookTopic } from '@/entities/workbook';
import { ALL_CATEGORIES } from '../config/topic-filter';
import { filterTopics } from '../lib/filter-topics';
import type { CategoryFilter, TopicFilter } from '../lib/filter-topics';
import { topicSearchText } from '../lib/topic-search-text';

export interface TopicSearch {
  filter: TopicFilter;
  shown: readonly WorkbookTopic[];
  suggestion: string | null;
  setQuery: (query: string) => void;
  setCategory: (category: string) => void;
}

const INITIAL_FILTER: TopicFilter = { query: '', category: ALL_CATEGORIES };

const toCategoryFilter = (value: string): CategoryFilter =>
  WORKBOOK_CATEGORIES.find((category) => category === value) ?? ALL_CATEGORIES;

export const useTopicSearch = (): TopicSearch => {
  const [filter, setFilter] = useState<TopicFilter>(INITIAL_FILTER);

  const shown = filterTopics(WORKBOOK_TOPICS, filter, topicSearchText);
  const inCategory = filterTopics(WORKBOOK_TOPICS, { ...filter, query: '' }, topicSearchText);

  return {
    filter,
    shown,
    suggestion:
      shown.length === 0
        ? suggestQuery(
            filter.query,
            inCategory.map((topic) => topicSearchText(topic.id)),
          )
        : null,
    setQuery: (query) => {
      setFilter({ ...filter, query });
    },
    setCategory: (category) => {
      setFilter({ ...filter, category: toCategoryFilter(category) });
    },
  };
};
