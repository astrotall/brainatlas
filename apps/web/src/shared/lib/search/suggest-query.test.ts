import { describe, expect, it } from 'vitest';
import { suggestQuery } from './suggest-query';

const TEXTS = ['гиппокамп и память человека', 'сон и биологические ритмы', 'dopamine reward'];

describe('suggestQuery', () => {
  it.each([
    ['a missing letter', 'гипокамп', 'гиппокамп'],
    ['an extra letter', 'гиппоккамп', 'гиппокамп'],
    ['a wrong letter', 'гиппакамп', 'гиппокамп'],
    ['two swapped letters', 'гиппокапм', 'гиппокамп'],
    ['a typo in another form of the word', 'пямять', 'память'],
    ['an English word', 'dopamien', 'dopamine'],
    ['one wrong word of two', 'гипокамп память', 'гиппокамп память'],
  ])('corrects %s', (_case, query, suggestion) => {
    expect(suggestQuery(query, TEXTS)).toBe(suggestion);
  });

  it.each([
    ['a query that already finds something', 'память'],
    ['an empty query', '   '],
    ['two mistakes in one word', 'гипакамб'],
    ['a short word', 'снн'],
    ['words that only meet in different texts', 'гиппокамп ритмы'],
    ['a pattern', '.*'],
  ])('suggests nothing for %s', (_case, query) => {
    expect(suggestQuery(query, TEXTS)).toBeNull();
  });
});
