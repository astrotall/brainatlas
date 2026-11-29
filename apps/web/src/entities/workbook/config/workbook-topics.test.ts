import { describe, expect, it } from 'vitest';
import { LOCALE } from '@/shared/config';
import {
  KEY_IDEAS,
  TOPIC_OPTIONS,
  TOPIC_QUESTIONS,
  WORKBOOK_CATEGORIES,
  WORKBOOK_TOPIC,
  WORKBOOK_TOPICS,
} from './workbook-topics';
import { WORKBOOK_TRANSLATIONS } from './workbook-translations';

describe('workbook topics', () => {
  it('lists every topic id once', () => {
    const ids = WORKBOOK_TOPICS.map((topic) => topic.id);

    expect(ids.toSorted()).toEqual(Object.values(WORKBOOK_TOPIC).toSorted());
  });

  it('has text for every topic, idea, question and option', () => {
    const { topics, categories } = WORKBOOK_TRANSLATIONS[LOCALE.RU];

    expect(Object.keys(categories).toSorted()).toEqual([...WORKBOOK_CATEGORIES].toSorted());
    expect(Object.keys(topics).toSorted()).toEqual(Object.values(WORKBOOK_TOPIC).toSorted());
    Object.values(topics).forEach((topic) => {
      expect(Object.keys(topic.keyIdeas)).toEqual(KEY_IDEAS);
      expect(Object.keys(topic.questions)).toEqual(TOPIC_QUESTIONS);
      Object.values(topic.questions).forEach((question) => {
        expect(Object.keys(question.options)).toEqual(TOPIC_OPTIONS);
      });
    });
  });
});
