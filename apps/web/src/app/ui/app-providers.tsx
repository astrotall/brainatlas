'use client';

import { QueryClientProvider } from '@tanstack/react-query';
import { useState } from 'react';
import type { ReactNode } from 'react';
import { I18nextProvider } from 'react-i18next';
import { ScrollToTopButton } from '@/features/scroll-to-top';
import { useLanguageSync } from '@/features/switch-language';
import { useThemeSync } from '@/features/switch-theme';
import { useRecordVisit } from '@/entities/visit';
import { i18n } from '@/shared/i18n';
import { createQueryClient } from '../config/query-client';

export interface AppProvidersProps {
  children: ReactNode;
}

export const AppProviders = ({ children }: AppProvidersProps): ReactNode => {
  useThemeSync();
  useLanguageSync();
  useRecordVisit();
  const [queryClient] = useState(createQueryClient);

  return (
    <QueryClientProvider client={queryClient}>
      <I18nextProvider i18n={i18n}>
        {children}
        <ScrollToTopButton />
      </I18nextProvider>
    </QueryClientProvider>
  );
};
