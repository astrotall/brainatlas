import { matchesQuery, suggestQuery } from '@/shared/lib';
import type { LibraryGroup, LibraryGroupId, LibrarySource } from '../config/library-sources';

export const ALL_GROUPS = 'all';

export type GroupFilter = LibraryGroupId | typeof ALL_GROUPS;

export interface LibraryFilter {
  query: string;
  group: GroupFilter;
}

export const filterLibrary = (
  groups: readonly LibraryGroup[],
  { query, group }: LibraryFilter,
  searchText: (source: LibrarySource) => string,
): LibraryGroup[] =>
  groups
    .filter((candidate) => group === ALL_GROUPS || candidate.id === group)
    .map((candidate) => ({
      id: candidate.id,
      sources: candidate.sources.filter((source) => matchesQuery(searchText(source), query)),
    }))
    .filter((candidate) => candidate.sources.length > 0);

export const suggestLibraryQuery = (
  groups: readonly LibraryGroup[],
  filter: LibraryFilter,
  searchText: (source: LibrarySource) => string,
): string | null =>
  filterLibrary(groups, filter, searchText).length > 0
    ? null
    : suggestQuery(
        filter.query,
        filterLibrary(groups, { ...filter, query: '' }, searchText).flatMap((group) =>
          group.sources.map(searchText),
        ),
      );

export const featuredLibrary = (groups: readonly LibraryGroup[]): LibraryGroup[] =>
  groups.map((group) => ({
    id: group.id,
    sources: group.sources.filter((source) => source.isFeatured === true),
  }));

export const countSources = (groups: readonly LibraryGroup[]): number =>
  groups.reduce((total, group) => total + group.sources.length, 0);
