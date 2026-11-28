import { useEffect } from 'react';
import { i18n } from '@/shared/i18n';
import { useLanguageStore } from './language-store';

export const useLanguageSync = (): void => {
  const locale = useLanguageStore((state) => state.locale);
  const hasHydrated = useLanguageStore((state) => state.hasHydrated);

  useEffect(() => {
    void useLanguageStore.persist.rehydrate();
  }, []);

  useEffect(() => {
    if (hasHydrated) {
      document.documentElement.lang = locale;
      void i18n.changeLanguage(locale);
    }
  }, [hasHydrated, locale]);
};
