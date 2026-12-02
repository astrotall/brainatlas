import { describe, expect, it } from 'vitest';
import { WORKBOOK_CATEGORY, WORKBOOK_TOPIC, WORKBOOK_TOPICS } from '@/entities/workbook';
import { ALL_CATEGORIES } from '../config/topic-filter';
import { filterTopics } from './filter-topics';
import type { TopicFilter } from './filter-topics';
import { topicSearchText } from './topic-search-text';

const ids = (filter: TopicFilter): string[] =>
  filterTopics(WORKBOOK_TOPICS, filter, topicSearchText).map((topic) => topic.id);

describe('filterTopics', () => {
  it('shows every topic for an empty or blank query', () => {
    expect(ids({ query: '', category: ALL_CATEGORIES })).toHaveLength(WORKBOOK_TOPICS.length);
    expect(ids({ query: '   ', category: ALL_CATEGORIES })).toHaveLength(WORKBOOK_TOPICS.length);
  });

  it.each([
    ['a Russian title word', 'Синапсы'],
    ['an English title word', 'synapses'],
    ['different case and spaces', '  СИНАПСЫ '],
    ['two words apart', 'дофамин рецептор'],
  ])('finds a topic by %s', (_case, query) => {
    expect(ids({ query, category: ALL_CATEGORIES })).toContain(WORKBOOK_TOPIC.SYNAPSE);
  });

  it('searches the keywords as well as the text', () => {
    expect(ids({ query: 'myelin', category: ALL_CATEGORIES })).toContain(WORKBOOK_TOPIC.NEURON);
  });

  it('limits the result to the chosen category', () => {
    const shown = filterTopics(
      WORKBOOK_TOPICS,
      { query: '', category: WORKBOOK_CATEGORY.BIOLOGY },
      topicSearchText,
    );

    expect(shown.map((topic) => topic.category)).toEqual([
      WORKBOOK_CATEGORY.BIOLOGY,
      WORKBOOK_CATEGORY.BIOLOGY,
    ]);
  });

  it('combines the query and the category', () => {
    expect(ids({ query: 'synapses', category: WORKBOOK_CATEGORY.BIOLOGY })).not.toContain(
      WORKBOOK_TOPIC.SYNAPSE,
    );
  });

  it.each(['zzzz-nothing', '.*', '<script>'])('finds nothing for %s', (query) => {
    expect(ids({ query, category: ALL_CATEGORIES })).toEqual([]);
  });
});
