import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { MAIN_CONTENT_ID } from '@/shared/config';

export const SkipLink = (): ReactNode => {
  const { t } = useTranslation('header');

  return (
    <a
      href={`#${MAIN_CONTENT_ID}`}
      className="sr-only rounded-full bg-accent text-body font-bold text-on-accent focus:not-sr-only focus:fixed focus:top-3 focus:left-5 focus:z-50 focus:flex focus:min-h-13 focus:items-center focus:px-7"
    >
      {t('skip')}
    </a>
  );
};
