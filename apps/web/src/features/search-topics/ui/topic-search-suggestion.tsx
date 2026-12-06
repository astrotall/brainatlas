'use client';

import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { SearchSuggestion } from '@/shared/ui';
import type { TopicSearch } from '../model/use-topic-search';

export interface TopicSearchSuggestionProps {
  search: TopicSearch;
}

export const TopicSearchSuggestion = ({ search }: TopicSearchSuggestionProps): ReactNode => {
  const { t } = useTranslation('common');

  return search.suggestion === null ? null : (
    <SearchSuggestion
      label={t('search.didYouMean')}
      suggestion={search.suggestion}
      onApply={search.setQuery}
    />
  );
};
