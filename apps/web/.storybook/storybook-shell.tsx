import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import type { ReactNode } from 'react';
import { I18nextProvider } from 'react-i18next';
import { manrope } from '../src/app/styles/fonts';
import { useLanguageStore } from '../src/features/switch-language';
import { useThemeStore } from '../src/features/switch-theme';
import { DARK_THEME_CLASS, THEME } from '../src/shared/config';
import type { Locale, Theme } from '../src/shared/config';
import '../src/entities/library';
import '../src/entities/workbook';
import '../src/features/take-quiz';
import '../src/screens/home';
import '../src/screens/privacy';
import { i18n } from '../src/shared/i18n';

export interface StorybookShellProps {
  theme: Theme;
  locale: Locale;
  children: ReactNode;
}

export const StorybookShell = ({ theme, locale, children }: StorybookShellProps): ReactNode => {
  const activeTheme = useThemeStore((state) => state.theme);
  const activeLocale = useLanguageStore((state) => state.locale);
  const [queryClient] = useState(
    () => new QueryClient({ defaultOptions: { queries: { retry: false } } }),
  );

  useEffect(() => {
    useThemeStore.setState({ theme, hasHydrated: true });
  }, [theme]);

  useEffect(() => {
    useLanguageStore.setState({ locale, hasHydrated: true });
  }, [locale]);

  useEffect(() => {
    document.documentElement.classList.toggle(DARK_THEME_CLASS, activeTheme === THEME.DARK);
  }, [activeTheme]);

  useEffect(() => {
    document.documentElement.lang = activeLocale;
    void i18n.changeLanguage(activeLocale);
  }, [activeLocale]);

  return (
    <QueryClientProvider client={queryClient}>
      <I18nextProvider i18n={i18n}>
        <div className={`${manrope.variable} min-h-screen bg-page font-sans text-ink`}>
          {children}
        </div>
      </I18nextProvider>
    </QueryClientProvider>
  );
};
