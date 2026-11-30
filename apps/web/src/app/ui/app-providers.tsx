'use client';

import { QueryClientProvider } from '@tanstack/react-query';
import { useState } from 'react';
import type { ReactNode } from 'react';
import { I18nextProvider } from 'react-i18next';
import { ScrollToTopButton } from '@/features/scroll-to-top';
import { useThemeSync } from '@/features/switch-theme';
import { useRecordVisit } from '@/entities/visit';
import type { Locale } from '@/shared/config';
import { i18nFor } from '@/shared/i18n';
import { createQueryClient } from '../config/query-client';

export interface AppProvidersProps {
  children: ReactNode;
  locale: Locale;
}

export const AppProviders = ({ children, locale }: AppProvidersProps): ReactNode => {
  useThemeSync();
  useRecordVisit();
  const [queryClient] = useState(createQueryClient);

  return (
    <QueryClientProvider client={queryClient}>
      <I18nextProvider i18n={i18nFor(locale)}>
        {children}
        <ScrollToTopButton />
      </I18nextProvider>
    </QueryClientProvider>
  );
};
