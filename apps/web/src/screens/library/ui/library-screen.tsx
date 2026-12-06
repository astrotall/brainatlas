'use client';

import { useState } from 'react';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { SiteFooter } from '@/widgets/site-footer';
import { NAV_KEY, SiteHeader } from '@/widgets/site-header';
import {
  ALL_GROUPS,
  countSources,
  filterLibrary,
  LIBRARY_GROUP_IDS,
  LIBRARY_GROUPS,
  LIBRARY_GROUP_COLOR,
  ResourceGroup,
  sourceSearchText,
  suggestLibraryQuery,
  useSourceLinks,
} from '@/entities/library';
import type { GroupFilter, LibraryFilter } from '@/entities/library';
import { MAIN_CONTENT_ID } from '@/shared/config';
import { PageHeading, Section, SelectField, TextField } from '@/shared/ui';
import { LibraryEmpty } from './library-empty';

const SEARCH_ID = 'library-search';
const FILTER_ID = 'library-filter';
const TOTAL = countSources(LIBRARY_GROUPS);
const INITIAL_FILTER: LibraryFilter = { query: '', group: ALL_GROUPS };

const toGroupFilter = (value: string): GroupFilter =>
  LIBRARY_GROUP_IDS.find((id) => id === value) ?? ALL_GROUPS;

export const LibraryScreen = (): ReactNode => {
  const { t } = useTranslation('library');
  const toLinks = useSourceLinks();
  const [filter, setFilter] = useState<LibraryFilter>(INITIAL_FILTER);
  const groups = filterLibrary(LIBRARY_GROUPS, filter, sourceSearchText);
  const options = [
    { value: ALL_GROUPS, label: t('page.filter.all') },
    ...LIBRARY_GROUP_IDS.map((id) => ({ value: id, label: t(`groups.${id}.title`) })),
  ];

  return (
    <div className="flex min-h-screen flex-col">
      <title>{t('page.meta.title')}</title>
      <SiteHeader activeItem={NAV_KEY.LIBRARY} />
      <main id={MAIN_CONTENT_ID} className="flex-1">
        <Section>
          <PageHeading
            eyebrow={t('page.eyebrow')}
            title={t('section.title')}
            lead={t('section.intro')}
          />
          <div className="flex flex-col gap-3">
            <div className="grid gap-4 md:grid-cols-[minmax(0,1fr)_16rem]">
              <TextField
                id={SEARCH_ID}
                type="search"
                autoComplete="off"
                label={t('page.search.label')}
                placeholder={t('page.search.placeholder')}
                value={filter.query}
                onChange={(event) => {
                  setFilter({ ...filter, query: event.target.value });
                }}
              />
              <SelectField
                id={FILTER_ID}
                label={t('page.filter.label')}
                options={options}
                value={filter.group}
                onChange={(event) => {
                  setFilter({ ...filter, group: toGroupFilter(event.target.value) });
                }}
              />
            </div>
            <p aria-live="polite" className="m-0 text-small text-muted">
              {t('page.count', { shown: countSources(groups), total: TOTAL })}
            </p>
          </div>
          {groups.length === 0 ? (
            <LibraryEmpty
              suggestion={suggestLibraryQuery(LIBRARY_GROUPS, filter, sourceSearchText)}
              onApply={(query) => {
                setFilter({ ...filter, query });
              }}
            />
          ) : (
            <div className="grid gap-14 md:grid-cols-2">
              {groups.map((group) => (
                <ResourceGroup
                  key={group.id}
                  heading="h2"
                  title={t(`groups.${group.id}.title`)}
                  tag={t(`groups.${group.id}.tag`)}
                  color={LIBRARY_GROUP_COLOR[group.id]}
                  links={toLinks(group.sources)}
                />
              ))}
            </div>
          )}
          <p className="m-0 max-w-heading text-small text-muted">{t('note')}</p>
        </Section>
      </main>
      <SiteFooter />
    </div>
  );
};
