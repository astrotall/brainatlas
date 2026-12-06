'use client';

import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { SearchSuggestion } from '@/shared/ui';

export interface LibraryEmptyProps {
  suggestion: string | null;
  onApply: (query: string) => void;
}

export const LibraryEmpty = ({ suggestion, onApply }: LibraryEmptyProps): ReactNode => {
  const { t } = useTranslation('library');
  const { t: tCommon } = useTranslation('common');

  return (
    <div className="flex flex-col gap-1">
      <p className="m-0 text-body text-muted">{t('page.empty')}</p>
      {suggestion === null ? null : (
        <SearchSuggestion
          label={tCommon('search.didYouMean')}
          suggestion={suggestion}
          onApply={onApply}
        />
      )}
    </div>
  );
};
