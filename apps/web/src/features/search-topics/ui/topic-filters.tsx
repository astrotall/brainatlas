'use client';

import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { WORKBOOK_CATEGORIES } from '@/entities/workbook';
import { SelectField, TextField } from '@/shared/ui';
import type { SelectOption } from '@/shared/ui';
import { ALL_CATEGORIES } from '../config/topic-filter';
import type { TopicSearch } from '../model/use-topic-search';

const SEARCH_ID = 'topic-search';
const FILTER_ID = 'topic-filter';

export interface TopicFiltersProps {
  search: TopicSearch;
}

export const TopicFilters = ({ search }: TopicFiltersProps): ReactNode => {
  const { t } = useTranslation('workbook');
  const options: SelectOption[] = [
    { value: ALL_CATEGORIES, label: t('filter.all') },
    ...WORKBOOK_CATEGORIES.map((category) => ({
      value: category,
      label: t(`categories.${category}`),
    })),
  ];

  return (
    <div className="grid gap-4 md:grid-cols-[minmax(0,1fr)_16rem]">
      <TextField
        id={SEARCH_ID}
        type="search"
        autoComplete="off"
        label={t('search.label')}
        placeholder={t('search.placeholder')}
        value={search.filter.query}
        onChange={(event) => {
          search.setQuery(event.target.value);
        }}
      />
      <SelectField
        id={FILTER_ID}
        label={t('filter.label')}
        options={options}
        value={search.filter.category}
        onChange={(event) => {
          search.setCategory(event.target.value);
        }}
      />
    </div>
  );
};
