import { describe, expect, it } from 'vitest';
import { LOCALES } from '@/shared/config';
import { i18n } from '@/shared/i18n';
import { LIBRARY_GROUP, LIBRARY_GROUPS } from '../config/library-sources';
import { ALL_GROUPS, countSources, featuredLibrary, filterLibrary } from './filter-library';
import type { LibraryFilter } from './filter-library';
import { sourceSearchText } from './source-search-text';

const ids = (filter: LibraryFilter): string[] =>
  filterLibrary(LIBRARY_GROUPS, filter, sourceSearchText).flatMap((group) =>
    group.sources.map((source) => source.id),
  );

describe('filterLibrary', () => {
  it('keeps every source for an empty or blank query', () => {
    const total = countSources(LIBRARY_GROUPS);

    expect(ids({ query: '', group: ALL_GROUPS })).toHaveLength(total);
    expect(ids({ query: '   ', group: ALL_GROUPS })).toHaveLength(total);
  });

  it.each([
    ['a Russian description word', 'сон', 'tedSleep'],
    ['an English description word', 'sleep', 'tedSleep'],
    ['another form of a Russian word', 'память', 'memoryEngrams'],
    ['two words apart', 'TED инсульт', 'tedStroke'],
    ['a kind', 'журнал', 'nature'],
    ['a host name', 'humanconnectome', 'connectome'],
    ['different case and spaces', '  TED ', 'tedStroke'],
  ])('finds a source by %s', (_case, query, id) => {
    expect(ids({ query, group: ALL_GROUPS })).toContain(id);
  });

  it.each(LOCALES)('finds every example the %s search field suggests', (locale) => {
    const examples = i18n.getFixedT(locale, 'library')('page.search.placeholder');
    const words = examples
      .replace(/^[^:]*:/u, '')
      .replace('…', '')
      .split(',');

    expect(words.length).toBeGreaterThan(1);
    words.forEach((query) => {
      expect(ids({ query, group: ALL_GROUPS }), query).not.toEqual([]);
    });
  });

  it('limits to one group and drops groups left empty', () => {
    const groups = filterLibrary(
      LIBRARY_GROUPS,
      { query: 'ted', group: LIBRARY_GROUP.VIDEOS },
      sourceSearchText,
    );

    expect(groups.map((group) => group.id)).toEqual([LIBRARY_GROUP.VIDEOS]);
  });

  it.each(['zzzz', '.*', '<script>'])('finds nothing for %s', (query) => {
    expect(filterLibrary(LIBRARY_GROUPS, { query, group: ALL_GROUPS }, sourceSearchText)).toEqual(
      [],
    );
  });
});

describe('featuredLibrary', () => {
  it('keeps every group and only the picks', () => {
    const featured = featuredLibrary(LIBRARY_GROUPS);

    expect(featured.map((group) => group.id)).toEqual(LIBRARY_GROUPS.map((group) => group.id));
    featured.forEach((group) => {
      expect(group.sources.every((source) => source.isFeatured === true)).toBe(true);
    });
  });
});
