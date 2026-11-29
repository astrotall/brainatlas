'use client';

import type { ReactNode } from 'react';
import { I18nextProvider } from 'react-i18next';
import { ScrollToTopButton } from '@/features/scroll-to-top';
import { useLanguageSync } from '@/features/switch-language';
import { useThemeSync } from '@/features/switch-theme';
import { i18n } from '@/shared/i18n';

export interface AppProvidersProps {
  children: ReactNode;
}

export const AppProviders = ({ children }: AppProvidersProps): ReactNode => {
  useThemeSync();
  useLanguageSync();

  return (
    <I18nextProvider i18n={i18n}>
      {children}
      <ScrollToTopButton />
    </I18nextProvider>
  );
};
