import { describe, expect, it } from 'vitest';
import { matchesQuery } from './matches-query';

const TEXT = 'обзор механизмов памяти и сна. memory review';

describe('matchesQuery', () => {
  it.each([
    ['an empty query', ''],
    ['a blank query', '   '],
    ['another case form of a Russian word', 'память'],
    ['words in any order with extra spaces', '  Memory   ПАМЯТЬ '],
    ['a part of a word', 'механ'],
  ])('matches %s', (_case, query) => {
    expect(matchesQuery(TEXT, query)).toBe(true);
  });

  it.each([
    ['one word of two is missing', 'память зрение'],
    ['a short word is kept whole', 'сны'],
    ['an English word is kept whole', 'memorya'],
    ['a pattern is plain text', '.*'],
  ])('does not match when %s', (_case, query) => {
    expect(matchesQuery(TEXT, query)).toBe(false);
  });
});
